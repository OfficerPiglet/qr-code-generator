# QR Code Generator

A single-page QR code generator for print, screens and laser cutting.

**Use it online:** https://officerpiglet.github.io/qr-code-generator/

**Use it offline:** press **Save for offline use** at the top of the page, then open the saved file whenever you need it. It works with no internet connection. Downloading this repository and opening `index.html` works too.

- `index.html`: the generator, in one file. Open it in a browser; it needs no build step and no internet.
  - **Code sets:** press **+ Add codes** and pick as many types as you like (any mix of the 19 types, up to 20 codes) to make several codes that share one style. Each code has its own content and can have its own caption. **Same density for every code** keeps module and logo sizes matched across the set. **Download all** saves them as a ZIP.
  - **Sizes:** every download is exactly the total width you set. SVGs carry the width in millimeters or inches, and PNGs record their resolution, so apps place them at that width.
  - **Projects:** **Save Project** saves every code and setting, logo included, in one `.json` file. **Open Project** loads it again, so you can change something (a color, say) and download the whole set again. The page keeps nothing in the browser: every visit and every reload starts from the defaults, and the browser asks before you leave or reload with changes you haven't saved as a project.
  - **Content types:** web links, text, email, phone, SMS, Wi-Fi, contacts, events and locations, plus social and payment profiles (Instagram, TikTok, Facebook, X, YouTube, LinkedIn, WhatsApp, Venmo, Cash App and PayPal) from just a username.
  - **Style:** a new page starts with black square modules at full size and solid square corner eyes. The eye center follows the eye frame's shape unless you tick **Use a different style for the eye center**.
  - **Logos:** PNG, JPG, SVG or DXF. A DXF logo's closed outlines are filled black, and inner outlines stay holes. Its lines, arcs, circles, ellipses, polylines (curved segments too), splines and blocks are read, and pieces that meet end to end are joined into closed shapes. Open lines, text and hatch fills can't be used.
  - **Captions:** **Caption only** puts the caption under or over the code, and **Border + caption** puts it in a band of the border. A caption has one or two lines (Enter starts the second), up to 40 characters each; a line that runs long is squeezed to fit the width.
  - **Caption fonts:** Sans, Bold sans, Serif, Monospace and **Bold stencil**. Bold stencil has a gap only where a letter encloses a counter, so the middles of letters stay attached when the caption is cut out, and letters like C and S stay whole. The gaps follow how each letter is built: the bowls of B, D, P, R, a, b, d, g, p and q come away from their stems along the stem's edge; the crossbar of the A comes away from its leg along the leg, and the e's from the left of its bowl, along the bowl's curve; O, o, 0, 6, 8 and 9 are cut through the middle, top and bottom; and the Q is cut through the top and along its tail. The 4 is redrawn with straight strokes of even weight and a full-height stem that the rest comes away from, and the g is the single-story kind, like the q with a round hooked tail. Downloaded SVGs and PNGs carry the font with them.
  - **DXF for laser cutting:** **DXF for laser cutting…** saves the selected code as two pieces, each its own DXF with cut lines only (no colors or fills). It isn't one of the regular downloads.
    - The **front** has a closed outline around every dark part, so those parts are cut out. The **backing** goes behind it and shows through the cuts.
    - Both pieces have the design's own outline, exactly the total width you set (in millimeters, or inches if you set inches), with rounded corners. A frame isn't cut; its area is plain sheet.
    - Six mounting holes, each centered 1.5 hole widths in from the edge and at least 1.5 hole widths from the QR code: one in each corner and one halfway down each side. The corners are rounded with a radius of 1.5 hole widths, around the corner holes; with no holes, the radius the Small holes would have.
    - If the design has a caption, the front cuts it too, in the design's caption font, so you add or remove it under Frame & caption. Where a letter's middle would fall out, like the inside of an O or an A, the preview shows it in red; choose Bold stencil as the caption font to keep the middles attached.

    Before saving, you choose the size of the mounting holes:
    - **Small:** 0.135", for 1/8" rivets, #4 fasteners, or M3 fasteners
    - **Medium:** 0.1975", for 3/16" rivets, #8 fasteners, or M5 fasteners
    - **Large:** 0.260", for 1/4" rivets, 1/4" fasteners, or M6 fasteners
    - **Extra large:** 0.400", for 3/8" fasteners, or M10 fasteners
    - **None:** no mounting holes.

    A size is greyed out when a hole's center would be less than 1.5 hole widths from the QR code, or a hole would come within 0.5 mm of the caption or of another hole; a bigger total width or a wider quiet zone makes room. If the size you chose doesn't fit, the largest one that does is used; with no room for even the Small holes, the pieces have none, and the dialog says so.

    Previews of both pieces then show what gets cut out, what would fall out of the front (in red) and what hangs on strips of material under 0.5 mm wide (in orange). Warnings name the cause:
    - solid eye frames, which are closed rings that free the square inside; the dialog suggests Separate modules under Eye frame construction, with the module size below 100%, so the frames are made of modules with material between them
    - light areas walled in by modules at 100% size
    - enclosed parts of a logo, like the inside of a D or a P
    - letters losing their insides
    - a logo that's a bitmap rather than a vector

    Each DXF is R12, with closed polylines and circles on the layers OUTLINE, HOLES, QR, LOGO and CAPTION.
- `tools/make-stencil-font.py`: makes the Bold stencil caption font from Archivo Black. It needs Python with fonttools and skia-pathops.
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

It also includes QR Stencil, the Bold stencil caption font, made from the font [Archivo Black](https://github.com/Omnibus-Type/ArchivoBlack) by Omnibus-Type: trimmed to Latin letters, with a gap cut only where a letter encloses a counter. `tools/make-stencil-font.py` makes it. Both fonts are under the SIL Open Font License 1.1, which is in `index.html`, next to the font.
