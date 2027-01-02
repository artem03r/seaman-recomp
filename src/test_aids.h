// Developer test aids for Seaman. Compiled only with -DSEAMAN_DEV_TEST_AIDS=ON (default OFF), so
// release builds contain none of this: no memory writes, no RAM dumps, no environment lookups.
// tools/savelab.py drives them; docs/testing.md describes the workflow.
#pragma once

namespace dream {
class System;
}

namespace seaman::test_aids {

// Read SEAMAN_POKE, SEAMAN_RAMDUMP and SEAMAN_CHEAT_FILE from the environment. Call once when the
// port starts.
void parse();
// Apply them for the current guest frame. Call once per vblank.
void run(dream::System& sys);

}  // namespace seaman::test_aids
