import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  async rewrites() {
    // Resolve the server-to-server origin; never send it to the browser.
    const backend = new URL(process.env.BACKEND_URL || "http://127.0.0.1:8000").origin;
    return [
      // FastAPI registers the chat POST with a trailing slash. Avoid a
      // backend redirect that could leak its internal host to the browser.
      { source: "/api/chat", destination: `${backend}/api/chat/` },
      {
        source: "/api/:path*",
        destination: `${backend}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
