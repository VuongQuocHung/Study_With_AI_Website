require('dotenv').config();
// Trigger nodemon reload sau khi thay đổi database URL trong .env

const express = require('express')
const path = require('path');
const cors = require('cors');
const { connectDB } = require("./configs/database.config");
const userRoutes = require('./routers/user.route');
const courseRoutes = require('./routers/course.route');

const app = express()
const port = 8000

app.use(cors());
// Parser JSON body
app.use(express.json());

connectDB();

app.get('/', (req, res) => {
  res.send('Trang chủ')
})

// Mount routers
app.use('/users', userRoutes);
app.use('/api/v1/users', userRoutes);
app.use('/courses', courseRoutes);

app.listen(port, () => {
  console.log(`Webiste đang chạy trên cổng ${port}`)
})

