require('dotenv').config();

const express = require('express')
const path = require('path');
const { connectDB } = require("./configs/database.config");

const app = express()
const port = 8000

connectDB();

app.get('/', (req, res) => {
  res.send('Trang chủ')
})

app.listen(port, () => {
  console.log(`Webiste đang chạy trên cổng ${port}`)
})
