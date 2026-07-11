require('dotenv').config();
// Trigger nodemon reload sau khi thay đổi database URL trong .env

const express = require('express')
const path = require('path');
const cors = require('cors');
const cookieParser = require('cookie-parser');
const mongoose = require('mongoose');
const { connectDB } = require("./configs/database.config");
const userRoutes = require('./routers/user.route');
const courseRoutes = require('./routers/course.route');
const documentRoutes = require('./routers/document.route');

const app = express()
const port = 8000

// Cấu hình CORS để hỗ trợ gửi nhận Cookie (credentials: true)
app.use(cors({
  origin: ['http://localhost:5173', 'https://c2-app-164.onrender.com'],
  credentials: true
}));

app.use(cookieParser());
// Parser JSON body
app.use(express.json());

connectDB();

app.get('/', (req, res) => {
  res.send('Trang chủ')
})

app.get('/health', (req, res) => {
  const dbReady = mongoose.connection.readyState === 1;
  res.status(dbReady ? 200 : 503).json({
    status: dbReady ? 'ok' : 'degraded',
    database: dbReady ? 'connected' : 'disconnected',
  });
});

// Mount routers
app.use('/users', userRoutes);
app.use('/api/v1/users', userRoutes);
app.use('/courses', courseRoutes);
app.use('/api/v1/documents', documentRoutes);

app.listen(port, () => {
  console.log(`Webiste đang chạy trên cổng ${port}`)
})
