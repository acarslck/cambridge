const path = require("node:path");

module.exports = {
  apps: [
    {
      name: "cambridge-privacy-site",
      script: path.join(__dirname, "site", "start.js"),
      args: ["--pull"],
      interpreter: "node",
      instances: 1,
      exec_mode: "fork",
      env: {
        NODE_ENV: "production",
      },
    },
  ],
};
