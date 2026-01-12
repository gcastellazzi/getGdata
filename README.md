# getGdata

Simple desktop tool to digitize curves from images or PDFs of Cartesian plots.

## Setup

```bash
python3 -m venv .venv_getGdata
source .venv_getGdata/bin/activate
pip install -r requirements.txt
```

## Run

```bash
python app.py
```

## Usage

1. Open an image or PDF.
2. Calibrate axes: click the origin, then a point on the X axis, then a point on the Y axis.
3. Start a new curve and click points along the curve.
4. Stop capture when finished, then start a new curve for additional traces.
5. Export CSV.

## Example

![Example curve digitization](Screenshot_example.png)

## Output format

CSV columns: `curve_id`, `point_index`, `x`, `y`.

## Notes

- PDF support requires `PyMuPDF` (included in `requirements.txt`).
- Use mouse wheel to zoom and right-click drag to pan.
