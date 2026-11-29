# QR Code Generator

A single-page QR code generator for print, screens and laser cutting.

**Use it online:** https://officerpiglet.github.io/qr-code-generator/

**Use it offline:** press **Save for offline use** at the top of the page, then open the saved file whenever you need it. It works with no internet connection. Downloading this repository and opening `index.html` works too.

- `index.html`: the generator, in one file. Open it in a browser; it needs no build step and no internet.
  - **Code sets:** press **+ Add codes** and pick as many types as you like (any mix of the 19 types, up to 20 codes) to make several codes that share one style. Each code has its own content and can have its own caption. **Same density for every code** keeps module and logo sizes matched across the set. **Download all** saves them as a ZIP.
  - **Projects:** **Save Project** saves every code and setting, logo included, in one `.json` file. **Open Project** loads it again, so you can change something (a color, say) and download the whole set again. The page keeps nothing in the browser: every visit and every reload starts from the defaults, and the browser asks before you leave or reload with changes you haven't saved as a project.
  - **Content types:** web links, text, email, phone, SMS, Wi-Fi, contacts, events and locations, plus social and payment profiles (Instagram, TikTok, Facebook, X, YouTube, LinkedIn, WhatsApp, Venmo, Cash App and PayPal) from just a username.
  - **Style:** a new page starts with black square modules at full size and solid square corner eyes. The eye center follows the eye frame's shape unless you tick **Use a different style for the eye center**.
  - **Logos:** PNG, JPG, SVG or DXF. A DXF logo's closed outlines are filled black, and inner outlines stay holes. Its lines, arcs, circles, ellipses, polylines (curved segments too), splines and blocks are read, and pieces that meet end to end are joined into closed shapes. Open lines, text and hatch fills can't be used.
  - **DXF for laser cutting:** **DXF for laser cutting…** saves the selected code as cut lines only, with no colors or fills: a closed outline around every dark part, sized from the print size you set (millimeters, or inches if you set inches). It isn't one of the regular downloads. Before saving, you choose:
    - **Include the frame and caption:** the frame becomes a ring along the outer edge, and the caption's letters are cut out.
    - **Add bridges:** cuts gaps across the frame and switches the caption to a stencil font, so nothing inside them falls out.

    A preview then shows what gets cut out, what would fall out with it (in red) and what hangs on strips of material under 0.5 mm wide (in orange). Warnings name the cause: solid eye frames (closed rings that free the square inside), light areas walled in by modules at 100% size, enclosed parts of a logo (like the inside of a D or a P), a closed frame, letters losing their insides, and a logo that's a bitmap rather than a vector. The DXF is R12 with closed polylines on four layers: QR, LOGO, FRAME and CAPTION.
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

`index.html` includes two open-source libraries so it works offline: [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) (MIT) and [JSZip](https://github.com/Stuk/jszip) (used under MIT; it includes pako, also MIT). Their license notices are in `index.html`, at the top of each one.

It also includes the font [Allerta Stencil](https://fonts.google.com/specimen/Allerta+Stencil) by Matt McInerney, used for captions with bridges in the DXF export, under the SIL Open Font License 1.1. Its license is in `index.html`, next to the font.
