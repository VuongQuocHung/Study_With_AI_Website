const mongoose = require('mongoose');
const { Resolver } = require('dns').promises;

module.exports.connectDB = async () => {
  try {
    let mongoUrl = process.env.MONGODB_URL;

    // Nếu dùng mongodb+srv://, resolve SRV bằng Google DNS riêng (không ảnh hưởng global DNS)
    // rồi chuyển sang mongodb:// chuẩn để tránh ECONNRESET
    if (mongoUrl.startsWith('mongodb+srv://')) {
      const resolver = new Resolver();
      resolver.setServers(['8.8.8.8', '8.8.4.4']);

      // Tách thông tin từ URL: mongodb+srv://user:pass@host/db?params
      const match = mongoUrl.match(/mongodb\+srv:\/\/([^:]+):([^@]+)@([^/]+)\/(.+)/);
      if (match) {
        const [, user, pass, srvHost, dbAndParams] = match;

        // Resolve SRV record để lấy danh sách host thật
        const records = await resolver.resolveSrv(`_mongodb._tcp.${srvHost}`);
        const hosts = records.map(r => `${r.name}:${r.port}`).join(',');

        // Xây URL mongodb:// chuẩn (thêm ssl + authSource)
        const separator = dbAndParams.includes('?') ? '&' : '?';
        mongoUrl = `mongodb://${user}:${pass}@${hosts}/${dbAndParams}${separator}ssl=true&authSource=admin`;

        console.log(`SRV resolved: ${records.length} host(s) found`);
      }
    }

    await mongoose.connect(mongoUrl, {
      serverSelectionTimeoutMS: 10000,
      socketTimeoutMS: 45000,
      family: 4,
      retryWrites: true,
      retryReads: true,
      maxPoolSize: 10,
      minPoolSize: 2,
      heartbeatFrequencyMS: 10000,
    });
    console.log("ket noi thanh cong");
  } catch (error) {
    console.log("ket noi that bai");
    console.log(error);
  }

  // Log sự kiện kết nối
  mongoose.connection.on('disconnected', () => {
    console.log('MongoDB mat ket noi. Dang thu ket noi lai...');
  });
  mongoose.connection.on('reconnected', () => {
    console.log('MongoDB da ket noi lai thanh cong!');
  });
  mongoose.connection.on('error', (err) => {
    console.log('MongoDB loi:', err.message);
  });
};