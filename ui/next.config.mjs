/** @type {import('next').NextConfig} */
const nextConfig = {
  images: {
    unoptimized: true,
  },
  async rewrites() {
    return [
      {
        source: "/api/backend/:path*",
        // Same address the server-side auth code uses (lib/auth/backend.ts); fixed at build time.
        destination: `${(process.env.SLR_API_INTERNAL_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "")}/api/:path*`,
      },
    ]
  },
}

export default nextConfig
