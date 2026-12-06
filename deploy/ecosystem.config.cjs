module.exports = {
  apps: [
    {
      name: 'quant-os-api',
      script: 'run_server.py',
      interpreter: '/home/stillworks/apps/quant-intelligence-os/backend/venv/bin/python',
      cwd: '/home/stillworks/apps/quant-intelligence-os/backend',
      env: {
        HOST: '127.0.0.1',
        PORT: '4008',
      },
    },
    {
      name: 'quant-os-web',
      script: 'serve.mjs',
      interpreter: '/home/stillworks/.local/node/bin/node',
      cwd: '/home/stillworks/apps/quant-intelligence-os/frontend',
      env: {
        PORT: '3008',
        API_HOST: '127.0.0.1',
        API_PORT: '4008',
      },
    },
  ],
};
