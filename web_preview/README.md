# Web Operations Dashboard UI

The Dashboard web app provides real-time interfaces for:
1. **Hospital Triage Command**: Live incoming crash alert feed, ICU bay reservation, decision buttons (Accept/Reject), and rejection cascade audit log.
2. **Police Control Terminal**: Live interactive Leaflet.js tactical map view, crash location markers, patrol unit route tracking, traffic clear & scene secured actions.
3. **Database Isolation Architecture**: Visual interactive flow diagram illustrating zero-trust security isolation separating raw user data from operational dispatch logs.

## Files
- `index.html`: Multi-role view layout structure
- `app.js`: Interactive UI logic, Leaflet map integration, and Socket.io client bridge
- `styles.css`: Obsidian Enterprise Design System styling

## Usage
Simply open `index.html` in any browser or launch with Live Server. Connects automatically to `http://localhost:3000`.
