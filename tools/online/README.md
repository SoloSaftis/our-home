# The demo on a web page

`build.py` makes a folder that any plain web host can show. The same Python program as in the download runs inside the visitor's browser with [Pyodide](https://pyodide.org), and the 3D house is drawn by the visitor's own graphics card with WebGL 2. No server takes part, so nothing pressed there is sent anywhere, and all of it is forgotten when the page closes.

```sh
python3 tools/online/build.py <the folder "package" from pyodide's npm file> <the tzdata wheel> <an empty folder>
```

Tried with Pyodide 314.0.8 and tzdata 2026.6. The downloaded files are not kept in this repository.
