const fs = require('fs');
const path = require('path');

const filePath = 'C:\\Users\\ADMIN\\.gemini\\antigravity-ide\\brain\\3722b902-961f-4aaf-bfce-fd38e7860fb8\\.system_generated\\steps\\207\\content.md';
const content = fs.readFileSync(filePath, 'utf-8');

const regex = /window\.publishProps\s*=\s*JSON\.parse\(\s*`([^`]+)`\s*\)/;
const match = content.match(regex);

if (match) {
  const data = JSON.parse(match[1]);
  const markdownDecoded = decodeURIComponent(data.markdown);
  fs.writeFileSync('d:\\STUDY\\C2-App-164\\backend\\models_decoded.md', markdownDecoded, 'utf-8');
  console.log('SUCCESS');
} else {
  console.log('NO MATCH');
}
