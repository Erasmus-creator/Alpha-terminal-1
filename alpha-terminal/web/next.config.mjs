// Fully static export: no server is needed, so any free static host can serve it.
// Relative asset paths let the site live in a sub-folder (GitHub Pages project sites).
export default { output: "export", assetPrefix: process.env.NODE_ENV === "production" ? "." : undefined, images: { unoptimized: true } };
