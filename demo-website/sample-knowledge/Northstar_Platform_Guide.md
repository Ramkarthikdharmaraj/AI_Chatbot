# Northstar Docs Platform Guide

Northstar Docs is a fictional developer documentation platform used for this website integration demo. This guide is the website chatbot's assigned knowledge base. The sample page describes features for illustration; answers must come from this file through Lumio's existing retrieval and Gemini pipeline.

## 1. Quickstart

The Northstar example SDK is installed with `npm install @northstar/sdk`. Create a client with a server-side API key, then call `documents.list()` to read available documentation collections. The example base URL is `https://api.northstar.dev/v1`. These names and URLs are fictional and are not live services.

```ts
import { Northstar } from "@northstar/sdk";

const client = new Northstar({ apiKey: process.env.NORTHSTAR_API_KEY });
const collections = await client.documents.list();
```

Keep the API key on the server. Never add it to browser JavaScript, a public environment variable, or a committed source file.

## 2. API fundamentals

The fictional API uses JSON over HTTPS. Resource paths use `/v1/collections`, `/v1/documents`, and `/v1/search`. A successful create request returns HTTP 201; a successful read returns HTTP 200. Invalid input returns HTTP 422 with field details. An unauthorized request returns HTTP 401. A request exceeding a limit returns HTTP 429 with a `Retry-After` header.

| Operation | Method | Path | Successful status |
| --- | --- | --- | --- |
| List collections | GET | `/v1/collections` | 200 |
| Create a document | POST | `/v1/documents` | 201 |
| Search documentation | POST | `/v1/search` | 200 |

## 3. Authentication

The example Northstar API uses a bearer API key in the `Authorization` header. A key belongs to one workspace and must be rotated if exposed. The demo recommends keeping separate keys for development and production. Browser visitors do not receive the workspace API key.

```http
Authorization: Bearer YOUR_SERVER_SIDE_KEY
```

The Lumio website chatbot uses a different mechanism: its public embed loader requests a short-lived visitor token for this website integration. The token is scoped to this website and cannot access the account owner's other documents. Lumio's server API key is not placed in the embed snippet.

## 4. Events and webhooks

The fictional Northstar platform defines `document.created`, `document.updated`, and `collection.published` events. Webhook handlers should verify a signature before processing an event, return a 2xx response after successful handling, and treat duplicate deliveries idempotently. The example delivery timeout is 10 seconds.

## 5. Documentation organization

A collection groups related documents. Guides introduce concepts, API reference pages describe requests and responses, and operational notes cover troubleshooting. Each article should have a descriptive heading and a short summary. When a section changes, its owner should review examples and linked pages.

## 6. Embedded help

This demo page loads Lumio's existing `/embed.js` script from the main chatbot frontend. The script asks the FastAPI backend for a website-scoped visitor token and creates a floating iframe. The iframe renders Lumio's existing embedded chat route and sends questions to `/public/chat/ask`. The backend retrieves only chunks assigned to this website, asks Google Gemini to answer from those chunks, and returns document citations. The floating chat can open and close without changing the host page's CSS.

If the assigned documentation does not contain an answer, the assistant should say that it could not find the information. The example guide does not specify pricing, uptime guarantees, a real production API service, or customer support hours.
