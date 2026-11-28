# QR Code Generator

A single-page QR code generator for print, screens and laser cutting.

**Use it online:** https://natanthefirst.github.io/qr-code-generator/

**Use it offline:** press **Save for offline use** at the top of the page, then open the saved file whenever you need it. It works with no internet connection. Downloading this repository and opening `index.html` works too.

- `index.html`: the generator, in one file. Open it in a browser; it needs no build step and no internet.
  - **Code sets:** press **+ Add codes** and pick as many types as you like (any mix of the 19 types, up to 20 codes) to make several codes that share one style. Each code has its own content and can have its own caption. **Same density for every code** keeps module and logo sizes matched across the set. **Download all** saves them as a ZIP.
  - **Projects:** **Save Project** saves every code and setting, logo included, in one `.json` file. **Open Project** loads it again, so you can change something (a color, say) and download the whole set again. The page keeps nothing in the browser: every visit and every reload starts from the defaults, and the browser asks before you leave or reload with changes you haven't saved as a project.
  - **Test scan:** the **Test scan** button in the Scanning card scores every code in the project and lists each score. It takes the same set of simulated phone photos of each code, at worse and worse angles, distance (pixels per module), focus, light and noise, and tries to read each one with two scanners, jsQR and ZXing. The score is the hardest level still read, from 0 to 100%:
    - **95%:** old phones in poor light, at steep angles (about 38°), from pretty far
    - **75%:** most phones, older ones too, in dim rooms and at clear angles (about 30°)
    - **50%:** recent phones in ordinary light, at a modest angle (about 20°), closer up
    - **25%:** only good phones in good light, held nearly straight on and close

    A plain black-and-white code of a few words scores about 95%. Nothing in the test is random: every level uses the same four photos, so the same code always gets the same score. The steepest angle tested is 44°. Print size doesn't change the score, only the scan distance shown with the specs: a bigger print can be scanned from farther away. The scanners are stored as text in the page and only start when a test runs, so they don't slow the page down. It's a simulation, so still scan a test print with a real phone before a big run.
  - **Content types:** web links, text, email, phone, SMS, Wi-Fi, contacts, events and locations, plus social and payment profiles (Instagram, TikTok, Facebook, X, YouTube, LinkedIn, WhatsApp, Venmo, Cash App and PayPal) from just a username.
- `tests/scan-matrix.html`: the scan test harness. It renders codes with the generator, degrades them like phone photos (fewer pixels, blur, noise, dim light, tilt, glare) and reads them with two decoders, jsQR and ZXing.

## Running the scan tests

The harness loads the generator in a frame, so it has to be served over http:

```bash
python -m http.server 8000
```

Then open http://localhost:8000/tests/scan-matrix.html and press a suite button. Each suite logs its results on the page and keeps them in `window.RESULTS`. The page lists what each suite found and which generator setting it informs.

## Where the warning thresholds live

All in `index.html`:

- `SCAN`: module size per style and density, contrast, quiet zone, print size and PNG resolution.
- `LOGO_MAX_LOAD` and `LOGO_REC_LOAD`: the largest and recommended logo, as a share of what the worst-hit error-correction block can repair. `logoLoad()` computes that load exactly from the codeword layout.

Change a threshold, then rerun the matching suite and the `validate` suite to check the generator's verdicts still match measured results.

## License

MIT. See [LICENSE](LICENSE).

`index.html` includes four open-source libraries so it works offline: [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) (MIT) and [JSZip](https://github.com/Stuk/jszip) (used under MIT; it includes pako, also MIT), plus the two scanners Test scan uses, [jsQR](https://github.com/cozmo/jsQR) and [ZXing for JS](https://github.com/zxing-js/library) (both Apache License 2.0; ZXing also includes code from jai-imageio under a BSD-style license). Their license notices are in `index.html`, at the top of each one.
