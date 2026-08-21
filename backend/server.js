require('dotenv').config();
const express = require('express');
const http = require('http');
const path = require('path');
const { Server } = require('socket.io');
const cors = require('cors');
const helmet = require('helmet');

const app = express();
app.use(helmet({ contentSecurityPolicy: false }));
app.use(cors());
app.use(express.json());

const server = http.createServer(app);
const io = new Server(server, {
  cors: { origin: '*', methods: ['GET', 'POST', 'PUT', 'DELETE'] }
});

const PORT = process.env.PORT || 3000;

// Serve static assets from dashboard
const dashboardPath = path.join(__dirname, '../cds-emergency-system/dashboard');
const webPreviewPath = path.join(__dirname, '../web_preview');
app.use(express.static(dashboardPath));
app.use('/preview', express.static(webPreviewPath));

// Health
app.get('/api/health', (req, res) => {
  res.json({ status: 'ONLINE', version: '2.4 ENTERPRISE', latency_ms: 2 });
});

io.on('connection', (socket) => {
  console.log(`[SOCKET] Client connected: ${socket.id}`);
  socket.on('TRIGGER_SIMULATED_CRASH', () => {
    io.emit('NEW_CRASH_ALERT', { timestamp: new Date().toISOString() });
  });
  socket.on('ACCEPT_INCIDENT', (data) => {
    io.emit('INCIDENT_ACCEPTED_SYNC', data);
  });
});

server.listen(PORT, () => {
  console.log(`Project Zenith Backend Server active on http://localhost:${PORT}`);
});
