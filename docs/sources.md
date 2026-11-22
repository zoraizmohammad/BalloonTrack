# Source register

Accessed 2026-11-08. Links below identify documentation, not tested hardware behavior. No physical device was connected or exercised during this implementation.

The local Windows environment was inspected after this document was drafted. `C:\Espressif\frameworks\esp-idf-v5.5\tools\cmake\version.cmake` declares ESP-IDF 5.5.0; `idf.py --version` reports v5.5. The installed tool manifest targets `esp32s3`, and the Xtensa compiler reports GNU 14.2.0 during CMake configuration. `idf.py build` completed for the output-free scaffold. This establishes a compile environment only, not the board revision, connector wiring, or hardware behavior. The Espressif online stable links below currently display v6.1, so implementation was checked against the installed 5.5 headers and APIs.

| Source | Version/date visible | Adopted evidence and limit |
| --- | --- | --- |
| [DFRobot SEN0581 product](https://www.dfrobot.com/product-2741.html) | Page copyright 2026 | SEN0581 is depth-only, nominal 100 × 100 at 20 fps and 0.15–1.5 m; USB and UART are listed. These are product figures, not measured rates or valid depth on a black balloon. |
| [DFRobot getting started](https://wiki.dfrobot.com/sen0581/docs/19872) | Revised 2026-01-24 | Type-C appears as a serial port; UART is a separate connector. The default host topology uses USB serial. |
| [DFRobot reference](https://wiki.dfrobot.com/sen0581/docs/19868) and its [secondary development manual](https://dfimg.dfrobot.com/nobody/wiki/c3924208a500637f253704769dfffcc3.pdf) | Manual dated 2022-09-26, 7 pages | Manual lists 00 FF header, a two-byte remaining length, 16 bytes of metadata, image bytes, additive low-byte checksum, and DD tail. It explicitly calls the image packet unstable. It does not define metadata layout, byte order, raw depth interpretation, or invalid codes well enough for metric decoding. Its 8-bit quantization modes include a nonlinear default, so pseudocolor or 8-bit values cannot be presumed metric depth. |
| [Espressif ESP32-S3-BOX-3 board guide](https://docs.espressif.com/projects/esp-board-manager/en/latest/references/boards/esp32_s3_box_3.html) | Current online guide, no pinned release | Main unit has Type-C for power/download/debug; dock Type-C is power input only. Board-specific expansion pins still need review against the purchased revision and schematic. |
| [Espressif USB Serial/JTAG guide](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/usb-serial-jtag-console.html) | Online stable currently labels ESP-IDF v6.1 | ESP32-S3 USB Serial/JTAG supports a CDC serial channel and flashing. This does not establish the installed course toolchain or the correct USB-port configuration. |
| [Espressif esp_timer guide](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/esp_timer.html) | Online stable currently labels ESP-IDF v6.1 | `esp_timer_get_time()` returns microseconds since timer initialization and restarts after deep sleep. MCU lease timeouts use this local monotonic domain. |
| [OpenCV KalmanFilter](https://docs.opencv.org/4.13.0/dd/d6a/classcv_1_1KalmanFilter.html) | OpenCV 4.13.0 online reference | `predict()` and `correct()` mutate filter state; look-ahead predictions must use copied state. The tested local runtime reports OpenCV 4.12.0. |
| [OpenCV calib3d](https://docs.opencv.org/4.13.0/d9/d0c/group__calib3d.html) | OpenCV 4.13.0 online reference | Pinhole projection depends on camera intrinsics and transforms; separate color/depth devices need measured registration. |

The DFRobot related-code RAR linked from the reference page could not be fetched by the documentation browser. Before enabling a real SEN0581 decoder, inspect that example, record a genuine raw capture from the exact firmware/output mode, verify the packet fields and quantization, and test split, malformed, and valid packets. A synthetic fixture alone cannot establish the manufacturer's protocol.

## Camera-only references checked 2026-11-21

| Source | Adopted evidence and limit |
| --- | --- |
| [Raspberry Pi remote access](https://www.raspberrypi.com/documentation/computers/remote-access.html) | SSH is the headless terminal route and must be enabled; no SSH connection to `balloon.local` was established during this patch. |
| [Raspberry Pi OS Python guidance](https://www.raspberrypi.com/documentation/computers/os.html) | Use a virtual environment for pip packages; `--system-site-packages` can expose apt-installed packages. Pi OS and architecture still require direct inspection before choosing packages. |
| [Raspberry Pi camera software](https://www.raspberrypi.com/documentation/accessories/camera-software.html) | Its libcamera tools document camera modules, not a requirement to use Picamera2 for a UVC C270. |
| [OpenCV video I/O properties](https://docs.opencv.org/4.x/d4/d15/group__videoio__flags__base.html) | V4L2 is a Linux backend; width, height, FPS, and properties are backend-dependent. Requests and readback are reported separately. |
| [Ultralytics COCO class list](https://github.com/ultralytics/ultralytics/blob/main/ultralytics/cfg/datasets/coco.yaml) | COCO lists sports ball and kite, but no balloon class. Generic COCO weights are not a balloon detector. |
| [Ultralytics ONNX export](https://docs.ultralytics.com/integrations/onnx) | Raw detection ONNX output can use `(1, 4 + classes, proposals)` when exported without graph NMS. The adapter supports that explicit contract; actual supplied weights still need validation. |

## GPIO and servo adapter references checked 2026-11-22

| Source | Adopted evidence and limit |
| --- | --- |
| [Raspberry Pi GPIO pinout](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#gpio-pinout) | On the standard 40-pin header, physical pin 40 is `GP21` and physical pin 11 is `GP17`. This does not verify the user's wire placement, voltage, input bias, or relay load. |
| [FEETECH adapter guide](https://ftservo.github.io/ftservo-wiki/tools/adapters/) | FE-URT-2 is a USB adapter with TTL and RS485 ports. Select the port, power, and signal pin order for the exact servo; adapter identity alone does not establish the motor model. |
| [FEETECH protocol guide](https://ftservo.github.io/ftservo-wiki/reference/protocol/) | Servo series can use different application protocols and register maps despite sharing an adapter. Do not infer a model-specific command set from the URT2 label. |
