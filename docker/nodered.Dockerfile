# Node-RED 4.1 with FlowFuse Dashboard 2 (the classic node-red-dashboard is deprecated).
FROM nodered/node-red:4.1.18-22
RUN npm install --no-audit --no-fund @flowfuse/node-red-dashboard@1.38.0
