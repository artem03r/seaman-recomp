// Seaman (USA, MK-51048 V1.001): port registration, Ninja widescreen patch,
// KB/M preset, and hooks for dreamcomp.
// Game facts and static analysis: docs/findings/phase-00.md, docs/findings/phase-02-render.md.

#include <algorithm>
#include <cstdint>

#include "dream/render/input.h"
#include "dream/runtime/sh4/abi.h"
#include "dream/runtime/system.h"
#include "dreamcomp/hook.h"
#include "dreamcomp/port.h"

namespace {

// Verified Ninja Ver 01100107 _nj_screen_ aspect globals in Seaman (USA, MK-51048 V1.001):
//   0x8C4AA4DC = _nj_screen_aspect_x_ (default 1.0f; multiplied directly into projected X in
//                fn_0c214554 and sibling Ninja projection pipelines).
//   0x8C4AA4E0 = _nj_screen_aspect_y_ (default 1.0f; used as init guard).
constexpr std::uint32_t kNjAspectXAddr = 0x8C4AA4DCu;
constexpr std::uint32_t kNjAspectYAddr = 0x8C4AA4E0u;
constexpr float kAspect4x3 = 4.0f / 3.0f;
constexpr float kMaxAspect = 32.0f / 9.0f;

void apply_widescreen(dream::System& sys, float aspect) {
    auto& m = sys.memory;
    const float ay = dreamcomp::read_f32(m, kNjAspectYAddr);
    // Only patch once Ninja has initialized _nj_screen_ (aspect_y == 1.0f).
    if (ay < 0.99f || ay > 1.01f)
        return;
    const float clamped = std::clamp(aspect, kAspect4x3, kMaxAspect);
    const float ax = (clamped > kAspect4x3 + 0.005f) ? (kAspect4x3 / clamped) : 1.0f;
    dreamcomp::write_f32(m, kNjAspectXAddr, ax);
}

// Seaman controls:
//   Stick / D-Pad = hand cursor movement in the vivarium tank
//   A             = Hold to Talk (microphone) / Grab & tap glass
//   B             = Cancel / Let go
//   L / R         = Camera / menu navigation triggers
//   Start         = Menu / Pause
dream::render::DeviceBindings seaman_wasd_mouse_preset() {
    using dream::render::BindSource;
    using dream::render::Binding;
    using dream::render::PadControl;

    dream::render::DeviceBindings d;
    auto key = [](const char* name) { return Binding{BindSource::Key, name, 1}; };
    auto mouse = [](const char* name) { return Binding{BindSource::MouseButton, name, 1}; };

    d[PadControl::StickUp] = key("W");
    d.slot(PadControl::StickUp, 1) = key("Up");
    d[PadControl::StickDown] = key("S");
    d.slot(PadControl::StickDown, 1) = key("Down");
    d[PadControl::StickLeft] = key("A");
    d.slot(PadControl::StickLeft, 1) = key("Left");
    d[PadControl::StickRight] = key("D");
    d.slot(PadControl::StickRight, 1) = key("Right");

    d[PadControl::Up] = key("Up");
    d[PadControl::Down] = key("Down");
    d[PadControl::Left] = key("Left");
    d[PadControl::Right] = key("Right");

    d[PadControl::A] = key("Space");
    d.slot(PadControl::A, 1) = mouse("left");
    d[PadControl::B] = mouse("right");
    d.slot(PadControl::B, 1) = key("X");
    d[PadControl::X] = key("C");
    d[PadControl::Y] = key("Z");
    d[PadControl::LeftTrigger] = key("Q");
    d[PadControl::RightTrigger] = key("E");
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
    // Keep polygons=false: Seaman's 3D aquarium back wall, rails, and sand cross-section are
    // ordinary translucent polygons (pt=4) sharing depths, so hud.polygons=true squishes them
    // back to 4:3 width and opens black gaps inside the tank at 16:9.
    p.hud.polygons = false;
    p.hud.backdrop_cover = 0.6f;
    return p;
}();

dreamcomp::RegisterPort g_register_port(kPortInfo);

}  // namespace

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
