import EmbeddedChat from "@/components/EmbeddedChat";

export default async function EmbedPage({ params }: { params: Promise<{ websiteId: string }> }) {
  const { websiteId } = await params;
  return <EmbeddedChat websiteId={websiteId} />;
}
