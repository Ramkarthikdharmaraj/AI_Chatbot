import Script from "next/script";

/** Loads the existing Lumio widget; the iframe keeps its styles and chat logic separate. */
export default function ChatbotIntegration() {
  const siteId = process.env.NEXT_PUBLIC_LUMIO_SITE_ID;
  const appUrl = process.env.NEXT_PUBLIC_LUMIO_APP_URL;
  const apiUrl = process.env.NEXT_PUBLIC_LUMIO_API_URL;

  if (!siteId || !appUrl || !apiUrl || siteId === "YOUR_SITE_UUID") return null;

  return <Script id="lumio-website-widget" src={`${appUrl.replace(/\/$/, "")}/embed.js`}
    strategy="afterInteractive" data-lumio-site={siteId} data-lumio-api={apiUrl} />;
}
