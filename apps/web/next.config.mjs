const exportMode = process.env.NEXT_OUTPUT === "export";

const nextConfig = exportMode
  ? { output: "export", trailingSlash: true, reactStrictMode: true }
  : { output: "standalone", reactStrictMode: true };

export default nextConfig;
