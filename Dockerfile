# Lightweight Dockerfile for Web QR Scanner Pro
FROM nginx:alpine

# Copy static web app files to Nginx default html directory
COPY index.html /usr/share/nginx/html/index.html
COPY styles.css /usr/share/nginx/html/styles.css
COPY app.js /usr/share/nginx/html/app.js
COPY jsQR.js /usr/share/nginx/html/jsQR.js
COPY qrcode.min.js /usr/share/nginx/html/qrcode.min.js

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
