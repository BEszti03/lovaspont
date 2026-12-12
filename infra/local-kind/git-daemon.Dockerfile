# Csak a helyi kind labor Git-szerveréhez. Nem része az alkalmazás
# éles artifactjának.
FROM alpine/git:2.45.2@sha256:16ad8e788e1d3b0c30f18da8dde5c0ace3b187445a62d8af893b003ca1e70592

# Az alpine/git alapimage nem tartalmazza a git-daemon binárist.
RUN apk add --no-cache git-daemon=2.45.4-r0
