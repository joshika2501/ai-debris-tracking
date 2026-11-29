# Debris AI frontend

The nine supplied HTML designs are available as separate pages under `pages/`, in the numbered order of the left sidebar. Their original markup and embedded scripts are preserved; `app.js` connects the sidebar routes, active navigation state, shared header search, and table exports.

From the project root, run:

```powershell
python -m http.server 8000 --directory frontend
```

Then open <http://localhost:8000>. The Python backend files remain separate and unchanged.
