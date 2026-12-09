# NidusLab frontend

Start FastAPI from `backend/` with `./.venv/Scripts/python.exe -B -m uvicorn ui_api:app`, then run `npm ci` and `npm run dev` here. The UI adapter provides verified quotes for evidence highlights. It also exposes the original assessment endpoint. `NIDUS_BACKEND_URL` can select a different local backend URL.

Run `npm run build` for TypeScript checks and a production bundle. `npm test` exercises the UI against mocked answers and the original PDF. Set `NIDUS_REAL_BACKEND=1` to include a real local FastAPI calculation.

The production bundle needs routing for the FastAPI endpoints and the fixed reference document URL. See [Phase 12](../docs/PHASE_12_FRONTEND_PDF_VIEWER.md).