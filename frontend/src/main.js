import { mount } from 'svelte'
import './app.css'
import App from './App.svelte'
import { initClientTelemetry } from './lib/clientTelemetry'

// Initialize client-side error telemetry radar
initClientTelemetry()

const app = mount(App, {
  target: document.getElementById('app'),
})

export default app
