const path = require("node:path");

module.exports = {
  apps: [
    {
      name: "cambridge-privacy-site",
      cwd: path.join(__dirname, "site"),
      script: "npm",
      args: "start",
      instances: 1,
      exec_mode: "fork",
      env: {
        NODE_ENV: "production",
      },
    },
  ],
};
