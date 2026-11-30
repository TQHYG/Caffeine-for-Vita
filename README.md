# Caffeine for Vita

Standalone PS Vita Quick Menu plugin (`*main` / `SceShell`) that provides 4-level keep-awake control directly inside the native Quick Menu — no QuickMenuReborn or kernel module required.

## Keep-Awake Modes

Always boots in **`Off`** on every reboot. Use **`<`** and **`>`** in the Quick Menu row to step through the 4 modes (bounded at both ends):

| Mode | Display Dimming | Display Off | Auto Suspend | Underlying `sceKernelPowerTick` |
| --- | :---: | :---: | :---: | --- |
| `Off` | Default | Default | Default | None (system default) |
| `Awake` | Allowed | Allowed | Blocked | `SCE_KERNEL_POWER_TICK_DISABLE_AUTO_SUSPEND` (`1`) |
| `Keep On` | Allowed | Blocked | Blocked | `DISABLE_AUTO_SUSPEND` (`1`) + `DISABLE_OLED_OFF` (`4`) |
| `No Dim` | Blocked | Blocked | Blocked | `SCE_KERNEL_POWER_TICK_DEFAULT` (`0`) |

## Installation

1. Download `caffeine.suprx` and `caffeine.rco` from the [Releases](https://github.com/TQHYG/Caffeine-for-Vita/releases) page (or GitHub Actions artifacts).
2. Copy the two files to your PS Vita:
   - `ur0:tai/caffeine.suprx`
   - `ur0:data/caffeine/caffeine.rco`
3. Add the plugin under `*main` in `ur0:tai/config.txt`:

```ini
*main
ur0:tai/caffeine.suprx
```

4. Reboot your PS Vita.

### Compatibility

Verified on PS Vita **3.65 Enso** running simultaneously under `*main` alongside `vitaQmBTLite`, `PSVshellPlus`, and `QuickMenuPlus`:
- Pure ScePaf UI built with `ScePaf-RE` (zero QuickMenuReborn dependency).
- Background power-tick worker uses kernel syscalls only and never touches ScePaf objects or memory.
- Positions cleanly above `PSVshellPlus` regardless of `config.txt` load order, with a native separator above the row.

## Building from Source

```bash
# 1. (Optional) Regenerate resource/texture/caffeine.png and resource/caffeine.rco
python3 tools/make_caffeine_icon.py resource/texture/caffeine.png
./tools/build_rco.sh

# 2. Build caffeine.suprx with VitaSDK
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
```

Outputs are staged in `build/caffeine.suprx` and `build/caffeine.rco`.

## License

MIT License — see [LICENSE](LICENSE). `third_party/paf/` contains VitaSDK adaptation files from `vitasdk-paf-component` / `vitaQmBTLite` (see [third_party/paf/README.md](third_party/paf/README.md)).
