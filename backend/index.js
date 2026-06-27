require('dotenv').config();

const express = require('express')
const path = require('path');
const { connectDB } = require("./configs/database.config");
const userRoutes = require('./routers/user.route');

const app = express()
const port = 8000

// Parser JSON body
app.use(express.json());

connectDB();

app.get('/', (req, res) => {
  res.send('Trang chủ')
})

// Mount routers
app.use('/users', userRoutes);
app.use('/api/v1/users', userRoutes);

app.listen(port, () => {
  console.log(`Webiste đang chạy trên cổng ${port}`)
})

