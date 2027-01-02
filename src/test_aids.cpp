// Developer test aids for Seaman: see test_aids.h. Not part of release builds.
//
// Environment (read once at start):
//   SEAMAN_RAMDUMP=FRAME[,FRAME...]  write the 16 MB of main RAM to ramdump-<frame>.bin in the
//                                    working directory at those guest frames (for diffing states).
//   SEAMAN_POKE=SPEC[,SPEC...]       write values every frame. SPEC is ADDR:TYPE:VALUE[@FROM]:
//                                    ADDR hex, TYPE f32/u32/u16/u8, FROM the first guest frame.
//   SEAMAN_CREATURE_POKE=SPEC[,...]  the same, but ADDR is an offset into every live creature object
//                                    (found by scanning once a second).
//   SEAMAN_CHEAT_FILE=PATH           a small text file re-read twice a second while the game runs,
//                                    so a tool outside the game can switch cheats on and off.
//
// Lines of the cheat file (anything else is ignored):
//   poke SPEC                 as SEAMAN_POKE
//   creature OFF:TYPE:VALUE   the same, but OFF (hex) is relative to every live creature object
//   watch ADDR:TYPE           report this value in PATH.status
//   cwatch OFF:TYPE           report this value for every live creature in PATH.status
//   dump N                    write ramdump-<frame>.bin once each time N changes
// PATH.status is rewritten once a second: the guest frame, the watched values and the creatures.
#include "test_aids.h"

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "dream/runtime/system.h"
#include "dreamcomp/hook.h"

namespace seaman::test_aids {

namespace {

struct Poke {
    std::uint32_t addr = 0;
    char type = '1';  // 'f' f32, '4' u32, '2' u16, '1' u8
    double value = 0;
    std::uint64_t from = 0;
};
struct Creature {
    std::uint32_t addr;
    char name[21];
};

// Creature objects: a virtual table pointer at +8 inside this range, a name string at +0xC and a
// pointer into the per-species table at +0x180 (which the save records and other look-alikes lack).
constexpr std::uint32_t kVtableLo = 0x8C129000u, kVtableHi = 0x8C12C000u;
constexpr std::uint32_t kSpeciesLo = 0x8C1304A8u, kSpeciesHi = 0x8C132000u;
constexpr std::uint32_t kHeapLo = 0x8C400000u, kHeapHi = 0x8D000000u;
constexpr std::uint32_t kObjectSize = 0x4F8u;  // the last field known to be used is at +0x4F4

std::vector<std::uint64_t> g_dump_frames;
std::vector<Poke> g_env_pokes, g_env_creature_pokes, g_pokes, g_creature_pokes, g_watch, g_creature_watch;
std::vector<Creature> g_creatures;
std::string g_file, g_file_text;
long g_dump_token = -1;
bool g_dump_now = false;

char type_code(const std::string& ty) {
    return ty == "f32" ? 'f' : ty == "u32" ? '4' : ty == "u16" ? '2' : '1';
}

// ADDR:TYPE[:VALUE[@FROM]]
bool parse_spec(const std::string& one, Poke& k) {
    const std::size_t c1 = one.find(':');
    if (c1 == std::string::npos)
        return false;
    const std::size_t c2 = one.find(':', c1 + 1);
    k.addr = static_cast<std::uint32_t>(std::strtoul(one.substr(0, c1).c_str(), nullptr, 16));
    k.type = type_code(one.substr(c1 + 1, c2 == std::string::npos ? c2 : c2 - c1 - 1));
    if (c2 == std::string::npos)
        return true;
    std::string val = one.substr(c2 + 1);
    const std::size_t at = val.find('@');
    if (at != std::string::npos) {
        k.from = std::strtoull(val.c_str() + at + 1, nullptr, 0);
        val.resize(at);
    }
    k.value = k.type == 'f' ? std::strtod(val.c_str(), nullptr)
                            : static_cast<double>(std::strtoll(val.c_str(), nullptr, 0));
    return true;
}

void parse_list(std::string rest, std::vector<Poke>& out) {
    while (!rest.empty()) {
        const std::size_t comma = rest.find(',');
        Poke k;
        if (parse_spec(rest.substr(0, comma), k))
            out.push_back(k);
        rest = comma == std::string::npos ? std::string() : rest.substr(comma + 1);
    }
}

template <typename M>
void write(M& m, const Poke& k, std::uint32_t addr) {
    const auto whole = static_cast<std::int64_t>(k.value);
    switch (k.type) {
        case 'f': dreamcomp::write_f32(m, addr, static_cast<float>(k.value)); break;
        case '4': m.write32(addr, static_cast<std::uint32_t>(whole)); break;
        case '2': m.write16(addr, static_cast<std::uint16_t>(whole)); break;
        default: m.write8(addr, static_cast<std::uint8_t>(whole)); break;
    }
}

template <typename M>
void print_value(std::FILE* out, M& m, char type, std::uint32_t addr) {
    switch (type) {
        case 'f': {
            const std::uint32_t bits = m.read32(addr);
            float v;
            std::memcpy(&v, &bits, 4);
            std::fprintf(out, "%g", static_cast<double>(v));
            break;
        }
        case '4': std::fprintf(out, "%u", static_cast<unsigned>(m.read32(addr))); break;
        case '2': std::fprintf(out, "%u", static_cast<unsigned>(m.read16(addr))); break;
        default: std::fprintf(out, "%u", static_cast<unsigned>(m.read8(addr))); break;
    }
}

template <typename M>
bool is_creature(M& m, std::uint32_t addr) {
    const std::uint32_t vt = m.read32(addr + 8);
    if (vt < kVtableLo || vt >= kVtableHi)
        return false;
    const std::uint32_t species = m.read32(addr + 0x180);
    if (species < kSpeciesLo || species >= kSpeciesHi)
        return false;
    // A real name is at least four letters; a single stray letter is a pointer that happens to
    // look like one.
    for (std::uint32_t i = 0; i < 4; ++i) {
        const std::uint8_t c = m.read8(addr + 0xC + i);
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')))
            return false;
    }
    return true;
}

template <typename M>
void find_creatures(M& m) {
    g_creatures.clear();
    for (std::uint32_t a = kHeapLo; a + kObjectSize < kHeapHi && g_creatures.size() < 64; a += 4) {
        if (!is_creature(m, a))
            continue;
        Creature c{a, {}};
        for (int i = 0; i < 20; ++i) {
            const std::uint8_t ch = m.read8(a + 0xC + static_cast<std::uint32_t>(i));
            if (ch < 0x20 || ch > 0x7E)
                break;
            c.name[i] = static_cast<char>(ch);
        }
        g_creatures.push_back(c);
        a += kObjectSize - 4;  // objects do not overlap: nothing inside this one is a creature
    }
}

void read_cheat_file() {
    std::FILE* in = std::fopen(g_file.c_str(), "rb");
    if (!in)
        return;
    std::string text;
    char buf[1024];
    for (std::size_t n; (n = std::fread(buf, 1, sizeof buf, in)) > 0;)
        text.append(buf, n);
    std::fclose(in);
    if (text == g_file_text)
        return;
    g_file_text = text;
    g_pokes = g_env_pokes;
    g_creature_pokes = g_env_creature_pokes;
    g_watch.clear();
    g_creature_watch.clear();
    std::size_t pos = 0;
    while (pos < text.size()) {
        std::size_t end = text.find('\n', pos);
        if (end == std::string::npos)
            end = text.size();
        std::string line = text.substr(pos, end - pos);
        pos = end + 1;
        while (!line.empty() && (line.back() == '\r' || line.back() == ' '))
            line.pop_back();
        const std::size_t sp = line.find(' ');
        if (sp == std::string::npos)
            continue;
        const std::string word = line.substr(0, sp), arg = line.substr(sp + 1);
        if (word == "poke")
            parse_list(arg, g_pokes);
        else if (word == "creature")
            parse_list(arg, g_creature_pokes);
        else if (word == "watch")
            parse_list(arg, g_watch);
        else if (word == "cwatch")
            parse_list(arg, g_creature_watch);
        else if (word == "dump") {
            const long token = std::strtol(arg.c_str(), nullptr, 0);
            if (g_dump_token != -1 && token != g_dump_token)
                g_dump_now = true;
            g_dump_token = token;
        }
    }
    if (g_dump_token == -1)
        g_dump_token = 0;
    std::printf("seaman test aids: cheat file now has %zu pokes, %zu creature pokes\n",
                g_pokes.size(), g_creature_pokes.size());
    std::fflush(stdout);
}

template <typename M>
void dump_ram(M& m, std::uint64_t f) {
    char name[64];
    std::snprintf(name, sizeof name, "ramdump-%llu.bin", static_cast<unsigned long long>(f));
    if (std::FILE* out = std::fopen(name, "wb")) {
        std::vector<std::uint32_t> buf(0x1000000u / 4u);
        for (std::uint32_t i = 0; i < buf.size(); ++i)
            buf[i] = m.read32(0x8C000000u + i * 4u);
        std::fwrite(buf.data(), 4, buf.size(), out);
        std::fclose(out);
        std::printf("seaman test aids: wrote %s\n", name);
        std::fflush(stdout);
    }
}

template <typename M>
void write_status(M& m, std::uint64_t f) {
    const std::string tmp = g_file + ".status.tmp", final_name = g_file + ".status";
    std::FILE* out = std::fopen(tmp.c_str(), "wb");
    if (!out)
        return;
    std::fprintf(out, "frame %llu\n", static_cast<unsigned long long>(f));
    for (const Poke& w : g_watch) {
        std::fprintf(out, "watch %08X ", static_cast<unsigned>(w.addr));
        print_value(out, m, w.type, w.addr);
        std::fputc('\n', out);
    }
    for (const Creature& c : g_creatures) {
        std::fprintf(out, "creature %08X %s", static_cast<unsigned>(c.addr), c.name);
        for (const Poke& w : g_creature_watch) {
            std::fputc(' ', out);
            print_value(out, m, w.type, c.addr + w.addr);
        }
        std::fputc('\n', out);
    }
    std::fclose(out);
    std::remove(final_name.c_str());
    std::rename(tmp.c_str(), final_name.c_str());
}

}  // namespace

void parse() {
    g_dump_frames.clear();
    g_env_pokes.clear();
    g_env_creature_pokes.clear();
    g_watch.clear();
    g_creature_watch.clear();
    g_creatures.clear();
    g_file.clear();
    g_file_text.clear();
    g_dump_token = -1;
    if (const char* e = std::getenv("SEAMAN_RAMDUMP")) {
        for (const char* p = e; *p;) {
            char* end = nullptr;
            g_dump_frames.push_back(std::strtoull(p, &end, 0));
            if (end == p)
                break;
            p = (*end == ',') ? end + 1 : end;
        }
    }
    if (const char* e = std::getenv("SEAMAN_POKE"))
        parse_list(e, g_env_pokes);
    if (const char* e = std::getenv("SEAMAN_CREATURE_POKE"))
        parse_list(e, g_env_creature_pokes);
    g_pokes = g_env_pokes;
    g_creature_pokes = g_env_creature_pokes;
    if (const char* e = std::getenv("SEAMAN_CHEAT_FILE"))
        g_file = e;
    if (!g_pokes.empty() || !g_creature_pokes.empty() || !g_file.empty() || !g_dump_frames.empty())
        std::printf("seaman test aids: %zu pokes and %zu creature pokes active%s%s\n", g_pokes.size(),
                    g_creature_pokes.size(), g_file.empty() ? "" : ", cheat file ", g_file.c_str());
}

void run(dream::System& sys) {
    if (g_dump_frames.empty() && g_pokes.empty() && g_creature_pokes.empty() && g_file.empty())
        return;
    auto& m = sys.memory;
    const std::uint64_t f = sys.spg.frames();
    if (!g_file.empty() && f % 30 == 0)
        read_cheat_file();
    for (const std::uint64_t want : g_dump_frames)
        if (want == f)
            dump_ram(m, f);
    if (g_dump_now) {
        g_dump_now = false;
        dump_ram(m, f);
    }
    for (const Poke& k : g_pokes)
        if (f >= k.from)
            write(m, k, k.addr);
    if (f % 60 == 0) {
        if (!g_creature_pokes.empty() || !g_creature_watch.empty())
            find_creatures(m);
        else
            g_creatures.clear();
        if (!g_file.empty())
            write_status(m, f);
    }
    for (const Creature& c : g_creatures) {
        if (!is_creature(m, c.addr))
            continue;
        for (const Poke& k : g_creature_pokes)
            if (f >= k.from)
                write(m, k, c.addr + k.addr);
    }
}

}  // namespace seaman::test_aids
