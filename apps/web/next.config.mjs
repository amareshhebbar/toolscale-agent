const exportMode = process.env.NEXT_OUTPUT === "export";

const base = { reactStrictMode: true, devIndicators: false };

const nextConfig = exportMode ? { ...base, output: "export", trailingSlash: true } : { ...base, output: "standalone" };

export default nextConfig;
