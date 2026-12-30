# Built from the repository's root, because the web app uses packages/contracts.
FROM node:24-trixie-slim AS base
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /repo
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/
COPY packages/contracts/package.json packages/contracts/
COPY tests/e2e/package.json tests/e2e/
RUN npm ci --ignore-scripts --no-audit --no-fund

# Used by "make check", "make contracts" and "make storybook".
# The source code is mounted, not copied.
FROM base AS tools
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN npx playwright install --with-deps --only-shell chromium

FROM base AS build
COPY packages/contracts packages/contracts
COPY apps/web apps/web
RUN npm run build --workspace @aasan/web

# What runs in production: only the files that Next.js traced as needed, and no root user.
FROM node:24-trixie-slim AS runtime
# npm is only needed to build. Leaving it out also leaves out its vulnerabilities.
RUN rm -rf /usr/local/lib/node_modules /usr/local/bin/npm /usr/local/bin/npx \
    /usr/local/bin/corepack /opt/yarn* /usr/local/bin/yarn*
WORKDIR /repo/apps/web
COPY --from=build /repo/apps/web/.next/standalone /repo
COPY --from=build /repo/apps/web/.next/static .next/static
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
USER node
EXPOSE 3000
HEALTHCHECK --interval=5s --timeout=3s --start-period=20s --retries=5 \
    CMD ["node", "-e", "fetch('http://127.0.0.1:3000/icon.svg').then((r) => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]
CMD ["node", "server.js"]
