const path = require("node:path");
const isWindows = process.platform === "win32";
const updateAndStart = "git pull && npm start";

module.exports = {
  apps: [
    {
      name: "cambridge-privacy-site",
      cwd: path.join(__dirname, "site"),
      ...(isWindows
        ? {
            script: process.env.ComSpec || "cmd.exe",
            args: ["/d", "/c", updateAndStart],
            interpreter: "none",
          }
        : {
            script: "sh",
            args: ["-c", updateAndStart],
            interpreter: "none",
          }),
      instances: 1,
      exec_mode: "fork",
      env: {
        NODE_ENV: "production",
      },
    },
  ],
};
