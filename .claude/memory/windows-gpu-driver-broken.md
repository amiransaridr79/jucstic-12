---
name: windows-gpu-driver-broken
description: "Windows PC has an AMD RX 5700 XT; its driver was broken on 2026-12-12 but fixed on 2026-12-13, ffmpeg h264_amf now works"
metadata:
  node_type: memory
  type: project
  originSessionId: d9f2147f-8c0b-4a29-8ab7-23e296d84e48
  modified: 2026-12-13T06:54:59.356Z
---

Windows machine: i5-9400F (6 cores, no iGPU) + AMD Radeon RX 5700 XT. On 2026-12-12 the GPU showed Status=Error and `h264_amf` failed ("AMFQueryVersion failed"). After the user reinstalled the driver (2026-12-13) Status=OK and `ffmpeg -c:v h264_amf -quality quality -rc cqp -qp_i 16 -qp_p 18 -qp_b 20` encodes fine. The RX 5700 XT has no AV1 encoder, so use h264_amf (or hevc_amf).

**Why:** the user asked for GPU rendering for better speed/quality.

**How to apply:** tools/parallax.py and tools/render_ep.py still hard-code libx264; switching them to h264_amf is possible but the Python parallax compositing is CPU-bound, so only encoding gets faster. If ffmpeg reports AMF errors again, re-check `Get-CimInstance Win32_VideoController` Status first.
