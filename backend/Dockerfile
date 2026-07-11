FROM node:22-alpine AS runtime

WORKDIR /app

# Khai báo môi trường Production
ENV NODE_ENV=production

# Copy file cấu hình package để cài đặt dependencies
COPY package.json yarn.lock ./

# Cài đặt thư viện (chỉ cài các thư viện cho production để tối ưu dung lượng)
RUN corepack enable && yarn install --frozen-lockfile --production=true

# Copy toàn bộ mã nguồn
COPY . .

# Khởi tạo user không có quyền root (best practice về bảo mật)
RUN addgroup -S app && adduser -S app -G app
RUN chown -R app:app /app
USER app

# Expose port mặc định của backend (port 8000 như khai báo trong index.js)
EXPOSE 8000

# Healthcheck để Docker tự động kiểm tra trạng thái sống của app
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8000/health >/dev/null || exit 1

# Lệnh khởi chạy ứng dụng (nên dùng node thay vì nodemon ở môi trường production)
CMD ["node", "index.js"]
