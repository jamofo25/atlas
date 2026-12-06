# Atlas Admin

Configuration interface for the [Atlas](https://github.com/atlas-consulting/atlas) Claude Code plugin. Lets an owner set company branding, manage team roles, review templates, configure guardrails, and export a config bundle — so consultants get a pre-configured plugin with no manual setup.

## Screens

- **Brand & Identity** — company name, short name, prefix, org slug, logo, brand color. Live preview of how names appear across the plugin.
- **Team** — add members with roles (Lead / Consultant / Technical), email, and client assignments.
- **Templates** — review and lock document templates. SOW and Change Order templates require legal review before the team can generate from them.
- **Guardrails** — toggle controls for all seven guard hooks (tool, network, git, auth, workspace, client, audit).
- **Integrations** — configure Smartsheet report IDs, Microsoft 365, Read AI, and Lucid connectors.
- **Export Bundle** — pre-flight checks, then download `atlas-bundle.zip` for the shared workspace folder.

## Run locally

```
npm install
npm run dev
```

## Build

```
npm run build
```

Output goes to `dist/` — deploy to any static host (Vercel, Netlify, GitHub Pages).

## Stack

React 18, TypeScript, Tailwind CSS, Zustand, Vite, JSZip. No backend.

## License

MIT
