# Controller firmware scaffold

`main/protocol.c` is a bounded v1 frame codec. `main/safety.c` is a hardware-free state machine. The ESP-IDF application calls the state machine with all prerequisites false. It has no serial transport, GPIO assignments, servo driver, or toy outputs. Do not flash it as an integrated controller.

ESP-IDF 5.5 is installed locally. From this directory in an activated ESP-IDF environment, run `idf.py set-target esp32s3` and `idf.py build`. `set-target` changes local build configuration only; `build` compiles without flashing. No firmware flash or connected-device operation is part of this workflow.

The local `idf.py build` completed for `esp32s3` and generated `build/balloontrack_controller.bin` (0x32c80 bytes). This is compilation evidence only; the application has no physical controller interfaces.

With a native C compiler, the software-only core test can be compiled from this directory:

```sh
cc -std=c11 -Wall -Wextra -Werror -Imain main/protocol.c main/safety.c tests/test_native.c -o test_native
./test_native
```

The native C compiler is unavailable in the current Windows environment, so this executable test has not been run here. The host's Python protocol tests should also read `fixtures/protocol_v1.json`.

The golden fixtures can be checked without a C toolchain using `node tests/check_vectors.cjs` from this directory.

The core transition rules are:

| From | Event | To |
| --- | --- | --- |
| Any non-fault state | stop, reconnect, or link expiry | DISARMED |
| Any state | fault | FAULT |
| FAULT | explicit clear with released button | DISARMED |
| DISARMED | valid digest, fresh link, reviewed mode request | TRACK_ONLY or MANUAL_UNLOADED |
| TRACK_ONLY | fresh target and all independently reviewed prerequisites | READY |
| READY | physical press edge after a release | SHOT_ACTIVE |
| SHOT_ACTIVE | next state-machine tick | WAIT_RELEASE |
| WAIT_RELEASE | physical release | DISARMED |

Only the core test passes `toy_output_enabled=true`. The application always passes false, so READY and SHOT_ACTIVE are unreachable in this build. No transport task or output task has been connected.

Before adding a motion output task, its interface must reject unmeasured positions, enforce speed and acceleration bounds from the reviewed hardware profile, and stop on lost feedback. The pure core only checks configured angle intervals and lease freshness; it does not claim those physical behaviors.
