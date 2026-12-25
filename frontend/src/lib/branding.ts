export function formatCompanyName(value: string): string {
  const clean = value.replace(/[^\p{L}\p{N}\s&'-]/gu, " ").replace(/\s+/g, " ").trim();
  return clean ? clean[0].toLocaleUpperCase() + clean.slice(1) : "Lumio";
}

export const COMPANY_NAME = formatCompanyName("lumio.");
