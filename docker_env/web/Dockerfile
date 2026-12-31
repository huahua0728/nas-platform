FROM node:22-alpine
WORKDIR /web/
COPY web/package.json web/yarn.lock ./
RUN yarn install --frozen-lockfile --non-interactive
COPY web/. .
RUN yarn build

FROM nginx:alpine
COPY ./docker_env/nginx/my.conf /etc/nginx/conf.d/my.conf
COPY --from=0 /web/dist /usr/share/nginx/html
