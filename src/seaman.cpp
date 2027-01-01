// Seaman (USA, MK-51048 V1.001): port registration, Ninja widescreen patch,
// KB/M preset, and hooks for dreamcomp.
// Game facts and static analysis: docs/findings/phase-00.md, docs/findings/phase-02-render.md.

#include <algorithm>
#include <atomic>
#include <cstdint>

#include "dream/render/input.h"
#include "dream/runtime/host_ext.h"
#include "dream/runtime/sh4/abi.h"
#include "dream/runtime/system.h"
#include "dreamcomp/hook.h"
#include "dreamcomp/port.h"

#ifdef SEAMAN_DEV_TEST_AIDS
#include "test_aids.h"
#endif

namespace {

// Verified Ninja Ver 01100107 _nj_screen_ aspect globals in Seaman (USA, MK-51048 V1.001):
//   0x8C4AA4DC = _nj_screen_aspect_x_ (default 1.0f; multiplied directly into projected X in
//                fn_0c214554 and sibling Ninja projection pipelines).
//   0x8C4AA4E0 = _nj_screen_aspect_y_ (default 1.0f; used as init guard).
constexpr std::uint32_t kNjAspectXAddr = 0x8C4AA4DCu;
constexpr std::uint32_t kNjAspectYAddr = 0x8C4AA4E0u;
constexpr float kAspect4x3 = 4.0f / 3.0f;
constexpr float kMaxAspect = 32.0f / 9.0f;

// Set to 4 frames every time Seaman's Storage Matrix tick (0x8C0ACD74) runs. Because the 4x3 blue
// grid lines are baked into the 640x480 full-screen backdrop quad (0x67DDE0), forcing aspect_x to
// 1.0f while the Storage Matrix is open keeps the 3D egg & food pellets dead-center inside their
// grid slots across every aspect ratio (16:9, 21:9, 32:9, 4:3).
std::atomic<int> g_storage_matrix_ttl{0};

void apply_widescreen(dream::System& sys, float aspect) {
    auto& m = sys.memory;
    const float ay = dreamcomp::read_f32(m, kNjAspectYAddr);
    // Only patch once Ninja has initialized _nj_screen_ (aspect_y == 1.0f).
    if (ay < 0.99f || ay > 1.01f)
        return;
    if (g_storage_matrix_ttl.load(std::memory_order_relaxed) > 0) {
        dreamcomp::write_f32(m, kNjAspectXAddr, 1.0f);
        return;
    }
    const float clamped = std::clamp(aspect, kAspect4x3, kMaxAspect);
    const float ax = (clamped > kAspect4x3 + 0.005f) ? (kAspect4x3 / clamped) : 1.0f;
    dreamcomp::write_f32(m, kNjAspectXAddr, ax);
}

void on_port_start(dream::System&, dreamcomp::Settings&) {
    g_storage_matrix_ttl.store(0, std::memory_order_relaxed);
#ifdef SEAMAN_DEV_TEST_AIDS
    seaman::test_aids::parse();
#endif
}

void on_port_vblank([[maybe_unused]] dream::System& sys, dreamcomp::Settings&) {
    int ttl = g_storage_matrix_ttl.load(std::memory_order_relaxed);
    if (ttl > 0)
        g_storage_matrix_ttl.store(ttl - 1, std::memory_order_relaxed);
#ifdef SEAMAN_DEV_TEST_AIDS
    seaman::test_aids::run(sys);
#endif
}

// Seaman controls (verified from official manual + live tank/Storage Matrix tests):
//   WASD          = Analog Stick (move hand cursor / highlight Storage Matrix slot)
//   Arrow Keys    = D-Pad (Habitat Operation Panel: LIGHT / HEATER / O2SUPPLY)
//   Space / LMB   = A (Hold to Talk / Confirm)
//   RMB / LShift  = X (Hand cursor / tickle; hold with R Trigger to GRAB items)
//   E / MMB       = R Trigger (hold with X to GRAB egg/food; with L for overhead view)
//   Q / Tab       = L Trigger (toggle Aquarium <-> Storage Matrix item case)
//   F / C         = B (hold + Stick to zoom camera in/out)
//   Z             = Y (close-up / lock-on Seaman)
//   Return        = Start (menu / pause)
dream::render::DeviceBindings seaman_wasd_mouse_preset() {
    using dream::render::BindSource;
    using dream::render::Binding;
    using dream::render::PadControl;

    dream::render::DeviceBindings d;
    auto key = [](const char* name) { return Binding{BindSource::Key, name, 1}; };
    auto mouse = [](const char* name) { return Binding{BindSource::MouseButton, name, 1}; };

    d[PadControl::StickUp] = key("W");
    d[PadControl::StickDown] = key("S");
    d[PadControl::StickLeft] = key("A");
    d[PadControl::StickRight] = key("D");

    d[PadControl::Up] = key("Up");
    d[PadControl::Down] = key("Down");
    d[PadControl::Left] = key("Left");
    d[PadControl::Right] = key("Right");

    d[PadControl::A] = key("Space");
    d.slot(PadControl::A, 1) = mouse("left");
    d[PadControl::X] = mouse("right");
    d.slot(PadControl::X, 1) = key("Left Shift");
    d[PadControl::RightTrigger] = key("E");
    d.slot(PadControl::RightTrigger, 1) = mouse("middle");
    d[PadControl::LeftTrigger] = key("Q");
    d.slot(PadControl::LeftTrigger, 1) = key("Tab");
    d[PadControl::B] = key("F");
    d.slot(PadControl::B, 1) = key("C");
    d[PadControl::Y] = key("Z");
    d[PadControl::Start] = key("Return");
    return d;
}

const dreamcomp::PortInfo kPortInfo = [] {
    dreamcomp::PortInfo p;
    p.id = "seaman";
    p.title = "Seaman";
    p.players = 1;
    p.show_mods = false;
    p.has_rumble = false;
    p.has_microphone = true;
    p.has_rtc_controls = true;
    p.default_fps = "60";
    p.wasd_mouse_preset = &seaman_wasd_mouse_preset;
    p.widescreen = &apply_widescreen;
    p.widescreen_anamorphic = true;
    p.max_aspect = kMaxAspect;
    p.hud.enabled = true;
    p.hud.min_shared = 2;
    p.hud.overlay_z = 1000.0f;
    p.hud.full_width = 600.0f;
    // Correct screen-space 2D UI polygons (CAUTION sign, Habitat panel, Storage Matrix 4x3 blue
    // boxes: all packed col_type==0 at z>=0.01) while leaving 3D aquarium walls/rails/sand
    // (float/intensity col_type 1/2 at z~0.0003) and 3D bubbles untouched.
    p.hud.polygons = true;
    p.hud.packed_polygons_only = true;
    p.hud.polygon_min_z = 0.01f;
    p.hud.backdrop_cover = 0.6f;
    p.hud.allow_edges = false;
    p.on_start = &on_port_start;
    p.on_vblank = &on_port_vblank;
    return p;
}();

dreamcomp::RegisterPort g_register_port(kPortInfo);

}  // namespace

DC_HOOK_ENTRY(storage_matrix_tick) {
    g_storage_matrix_ttl.store(4, std::memory_order_relaxed);
    return false;
}

// Metrowerks CodeWarrior __ptmf_scall thunk (0x8C0101BC..0x8C0101D2) ends with `jmp @r3`
// followed by a literal 0x0000 in the delay slot. Execute the exact pointer-to-member-function
// dispatch without tripping the translator's unimplemented(0x0000) trap at 0x0C0101D2.
DC_HOOK_ENTRY(ptmf_scall) {
    c.r[1] = m.read32(c.r[0]);
    c.r[2] = m.read32(c.r[0] + 4u);
    c.r[3] = m.read32(c.r[0] + 8u);
    c.t = static_cast<std::int32_t>(c.r[2]) >= 0;
    c.r[4] += c.r[1];
    c.cycles += 6;
    if (c.t) {
        c.r[3] += c.r[4];
        c.r[3] = m.read32(c.r[3]);
        c.r[3] += c.r[2];
        c.r[3] = m.read32(c.r[3]);
        c.cycles += 4;
    }
    c.cycles += 2;
    const std::uint32_t target = c.r[3];
    c.pc = 0x0C0101D0u;
    dream::sh4::call_indirect(c, m, target);
    return true;
}

// The SDK routine a title calls to leave the game (0x8C1F7E48). On a console it never returns: it
// jumps into the IP.BIN bootstrap or the BIOS system menu. Neither exists in a recompiled build, so
// the jump used to land on the "SEGA" text of the system area and stop the run with
// "fault: unimplemented instruction 0x0000 at 0x41474553".
// Seaman reaches it from the "internal clock does not match your habitat file" caution screen,
// which appears when the clock is earlier than the save (the launcher's own clock controls, a
// time zone change or the end of daylight saving can all do that), and from four other sites.
// Leaving the game is closing it here: ask the launcher to quit as closing the window does, and
// keep the guest idling on a harmless leaf routine until the launcher stops the run at the next
// vblank. Headless runs have no launcher to ask and simply idle until their frame limit.
DC_HOOK_ENTRY(exit_to_system) {
    std::printf("seaman: the game asked to return to the system menu, closing. If this followed "
                "the clock caution screen, the clock is earlier than the habitat file: advance it "
                "(launcher clock controls or --rtc-offset) and start again.\n");
    std::fflush(stdout);
    if (auto& quit = dream::host::host_controls().quit)
        quit();
    constexpr std::uint32_t kIdleLeaf = 0x8C1F7EA8u;  // reads a port register and returns
    for (;;) {
        c.pc = 0x0C1F7E48u;
        dream::sh4::call_indirect(c, m, kIdleLeaf);
    }
    return true;
}
