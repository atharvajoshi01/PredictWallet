# Technical Decisions

Why each tool was chosen over alternatives.

## Backend Framework: FastAPI (not Flask, Django)
- 2x faster than Flask, async-native
- Auto-generates OpenAPI docs from type hints
- Pydantic integration means schemas defined once, validated everywhere
- Industry standard for ML model serving in 2026

## Transaction Categorizer: LightGBM (not XGBoost, Random Forest)
- 3x faster training than XGBoost on our text+tabular features
- Handles high-cardinality text features (TF-IDF) natively
- Lower memory footprint with same accuracy (94%+)
- scikit-learn compatible API — swappable if needed

## Cash Flow Forecaster: NeuralProphet (not Prophet, ARIMA)
- 55-92% more accurate than Prophet on real-world benchmarks
- PyTorch-native — same ecosystem as rest of our ML stack
- Auto-detects weekly/monthly seasonality
- Explainable decomposition (trend + seasonality + holidays)
- Fallback: linear projection for <60 days of data

## Anomaly Detector: Isolation Forest via PyOD (not autoencoders, LOF)
- Unsupervised — no labeled anomaly data needed
- O(n log n) complexity — fast on any dataset size
- PyOD provides 40+ algorithms with consistent API — easy to swap
- 5% contamination rate catches real outliers without over-flagging

## Risk Scorer: Weighted Ensemble (not ML model)
- Fully explainable — every point in the score is traceable to a factor
- No black box — users and recruiters can understand why score = 42
- Calibrated for human interpretation (0-100, green/yellow/red)
- SHAP-style factor attribution built in

## RAG Pipeline: ChromaDB + Ollama (not Pinecone, OpenAI)
- ChromaDB: embedded (no server), zero setup, persistent on disk
- Ollama: free, local, private — user's data never leaves their device
- Default ONNX embeddings — no sentence-transformers segfault issues
- Direct HTTP calls to Ollama — more reliable than LangChain wrapper in uvicorn

## Database: SQLite (not PostgreSQL, MongoDB)
- Zero configuration — just works
- Single file — easy to backup, deploy, containerize
- Sufficient for single-user financial data (<100K transactions)
- Upgrade path: swap to Neon PostgreSQL for cloud deployment

## Frontend: Next.js + shadcn/ui (not Streamlit, Dash)
- Streamlit re-runs entire script on every click — unacceptable for production
- Next.js renders only changed components — instant interactions
- shadcn/ui gives us premium fintech-grade UI with zero CSS fighting
- Vercel deploys for free with global CDN (<1 sec load)
- React component model scales to real product features

## Charts: Recharts (not Plotly, D3)
- React-native — no DOM manipulation hacks
- 10x lighter than Plotly (80KB vs 800KB)
- Responsive, animated, interactive out of the box
- Sufficient for line charts, bar charts, area charts, pies

## PDF Parsing: pdfplumber (not Camelot, Tabula)
- Handles Chase credit card statements (text-based, not table-based)
- Custom regex parser for Chase-specific format (MM/DD MERCHANT AMOUNT)
- Fallback to table extraction for other bank formats
- No Java dependency (unlike Tabula)

## Deployment: Vercel + HuggingFace Spaces (not Railway, Render)
- Vercel: free, fastest CDN (300+ global nodes), auto-deploys from GitHub
- HuggingFace: free, 16GB RAM, Docker support, ML community visibility
- Both truly $0 — no credit card, no trial expiration
- Keep-alive via cron-job.org prevents cold starts
