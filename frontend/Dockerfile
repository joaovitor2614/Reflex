FROM node:24-alpine

WORKDIR /app

# The Cypress binary is not needed (or supported on alpine) inside the dev container.
ENV CYPRESS_INSTALL_BINARY=0

COPY package.json package-lock.json ./
# Local stand-in referenced by "overrides" in package.json.
COPY vendor ./vendor
RUN npm ci

COPY . .

EXPOSE 5173
CMD ["npm", "run", "dev"]
