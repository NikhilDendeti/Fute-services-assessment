import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Briefline",
    short_name: "Briefline",
    description: "One approved brief, every team aligned.",
    start_url: "/",
    display: "standalone",
    background_color: "#f1eee8",
    theme_color: "#151513",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
    ],
  };
}
