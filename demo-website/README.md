# Northstar Docs demo website

A separate Next.js, React, TypeScript, and Tailwind CSS site that demonstrates the existing Lumio website widget. The fictional page content is presentation only. Chat answers come from Lumio's FastAPI, FAISS, and Google Gemini RAG pipeline, using the assigned [Northstar Platform Guide](sample-knowledge/Northstar_Platform_Guide.md) and the owner's hospital knowledge-base PDF.

## Run locally

From the repository root, use three terminals:

```bash
# Terminal 1: FastAPI and Gemini (reads backend/.env)
./backend/run-dev.sh
```

```bash
# Terminal 2: the existing Lumio frontend, embed script, and iframe route
cd frontend
npm install
npm run dev -- --port 3000
```

```bash
# Terminal 3: the independent demonstration website
cd demo-website
npm install
# If .env.local does not exist, copy .env.local.example and enter your public site ID.
npm run dev
```

Open [http://localhost:3002](http://localhost:3002). The backend runs on `http://localhost:8000`; the main Lumio frontend runs on `http://localhost:3000`. No separate `embed-widget/` server exists: `frontend/public/embed.js` and `frontend/src/app/embed/[websiteId]` are the already-developed widget.

The local `.env.local` is configured with a website integration created for `http://localhost:3002`. Its **All current and future documents in my workspace** mode is enabled. The demo searches the same completed documents owned by this Lumio account, including the Northstar guide and the existing hospital PDF. New uploads through the main frontend are indexed into the same owner FAISS store and become searchable in the demo without another upload or widget reload. The local `.env.local` is ignored by Git. On another machine, sign in to Lumio at `http://localhost:3000`, upload the sample Markdown guide and any hospital document you want the demo to answer from, create a **Website embeds** integration, add `http://localhost:3002` to its authorized origins, select **All current and future documents in my workspace**, and put the public integration ID in `demo-website/.env.local`. The server API key is not used by the browser embed and must never be placed in a `NEXT_PUBLIC_` variable. Changing access mode invalidates existing visitor tokens, so reload the demo page once afterward.

## Widget connection

`src/components/ChatbotIntegration.tsx` loads the existing `http://localhost:3000/embed.js` script through Next.js `Script` with these public data attributes:

- `data-lumio-site`: the website integration UUID.
- `data-lumio-api`: the FastAPI origin.

The script sends a browser-origin bootstrap request to FastAPI. Once that origin is authorized, FastAPI returns a short-lived website visitor token and public branding. The script creates a floating iframe pointing to Lumio's existing `/embed/{websiteId}` route and passes the token with an origin-checked `postMessage`. The iframe calls `/public/chat/ask`; the backend resolves the current completed documents owned by the integration's account, searches their existing chunks and FAISS vectors, and asks Gemini to answer from retrieved evidence. Citations, loading indicators, errors, open/close state, and transcript display belong to the existing widget. The iframe isolates widget CSS and JavaScript from this website.

Change chatbot name, logo, color, welcome message, position, domains, or document assignment in Lumio's **Website embeds** dashboard. The demonstration site does not store a Gemini key, database credentials, or a website server API key.

For production, set `NEXT_PUBLIC_LUMIO_APP_URL` and `NEXT_PUBLIC_LUMIO_API_URL` to the deployed HTTPS origins, authorize the demo website's exact origin in Lumio, and include the deployed Lumio frontend origin in backend `CORS_ORIGINS` so the iframe can reach the API. See [WEBSITE_INTEGRATION.md](../WEBSITE_INTEGRATION.md) for the full security and installation notes.

## Project layout

```text
demo-website/
  src/app/                 home page, layout, Tailwind and responsive styles
  src/components/          navbar, hero, features, docs, about, footer, widget loader
  src/config/site.ts       site text and navigation
  sample-knowledge/        a Markdown file uploaded to this account's RAG knowledge base
  .env.local.example       public widget configuration template
  next.config.ts           Next.js configuration
  postcss.config.mjs       Tailwind CSS v4 PostCSS plugin
```
