import About from "@/components/About";
import ChatbotIntegration from "@/components/ChatbotIntegration";
import Documentation from "@/components/Documentation";
import Features from "@/components/Features";
import Footer from "@/components/Footer";
import Hero from "@/components/Hero";
import Navbar from "@/components/Navbar";

export default function HomePage() {
  return <>
    <Navbar />
    <main><Hero /><Features /><Documentation /><About /></main>
    <Footer />
    <ChatbotIntegration />
  </>;
}
