# Demo: Scaffold a React App with Tailwind CSS

## Prompt

```
Scaffold a React frontend with a Node backend and Tailwind CSS.
Put the frontend in ./myapp/client and the backend in ./myapp/server.
Open the project in VS Code when done.
```

## Expected Flow

1. FRIDAY detects the OS and shell environment
2. Creates directory structure:
   ```
   myapp/
   ├── client/    # React + Tailwind
   └── server/    # Node.js backend
   ```
3. Runs `npx create-vite@latest client -- --template react` inside `myapp/`
4. Installs Tailwind CSS in the client:
   ```bash
   cd myapp/client && npm install -D tailwindcss @tailwindcss/vite
   ```
5. Configures `vite.config.js` to include the Tailwind plugin
6. Updates `src/index.css` with `@import "tailwindcss"`
7. Creates `myapp/server/server.js` with a basic Express setup
8. Runs `cd myapp/server && npm init -y && npm install express`
9. Opens `myapp/` in VS Code via `open_in_ide`

## Verification

After the demo, you should be able to:

```bash
cd myapp/client && npm run dev    # Vite dev server starts
cd myapp/server && node server.js # Express server starts
```

## Notes

- FRIDAY will ask for confirmation before each write/shell operation
  (unless `FRIDAY_AUTO_APPROVE=true` is set in `.env`)
- All commands are logged to `friday.log` with timestamps
- The agent adapts commands for Linux vs macOS automatically
