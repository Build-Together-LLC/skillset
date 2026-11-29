// Find the system Chrome or Chromium on Linux, macOS and Windows. CHROME (or CHROME_PATH) wins.
// Returns undefined when none is found, so Playwright falls back to a browser it downloaded itself, if there is one.
//   node browser.js      prints the path, or nothing
const fs = require('fs');

function browserPath() {
  const candidates = [
    process.env.CHROME, process.env.CHROME_PATH,
    '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium',
    'C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  ];
  return candidates.find((p) => p && fs.existsSync(p));
}

module.exports = { browserPath };
if (require.main === module) process.stdout.write(browserPath() || '');
