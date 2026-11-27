<script>
  export let name = '';
  export let size = 18;
  export let className = '';
  export let color = 'currentColor';
</script>

<svg
  xmlns="http://www.w3.org/2000/svg"
  width={size}
  height={size}
  viewBox="0 0 24 24"
  fill="none"
  stroke={color}
  stroke-width="2"
  stroke-linecap="round"
  stroke-linejoin="round"
  class="inline-block flex-shrink-0 {className}"
>
  {#if name === 'admin_panel_settings' || name === 'shield' || name === 'security'}
    <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    <path d="M12 11a2 2 0 1 0 0-4 2 2 0 0 0 0 4z" />
    <path d="M12 11v4" />

  {:else if name === 'badge' || name === 'user' || name === 'person'}
    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
    <circle cx="12" cy="7" r="4" />

  {:else if name === 'key'}
    <path d="m21 2-2 2m-1.5 1.5L14 9l-2-2-4 4 2 2-3 3H3v4h4v-2h2v-2h2l4-4 2 2 3.5-3.5" />
    <circle cx="15.5" cy="8.5" r="1.5" />

  {:else if name === 'lock' || name === 'lock_clock' || name === 'vpn_lock'}
    <rect width="18" height="11" x="3" y="11" rx="2" ry="2" />
    <path d="M7 11V7a5 5 0 0 1 10 0v4" />
    {#if name === 'lock_clock'}
      <circle cx="12" cy="16.5" r="1.5" />
    {:else if name === 'vpn_lock'}
      <circle cx="12" cy="16.5" r="1" />
      <path d="M12 17.5v1.5" />
    {/if}

  {:else if name === 'login'}
    <path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4" />
    <polyline points="10 17 15 12 10 7" />
    <line x1="15" x2="3" y1="12" y2="12" />

  {:else if name === 'logout' || name === 'power'}
    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
    <polyline points="16 17 21 12 16 7" />
    <line x1="21" x2="9" y1="12" y2="12" />

  {:else if name === 'verified_user' || name === 'shield_check' || name === 'check_circle'}
    {#if name === 'check_circle'}
      <circle cx="12" cy="12" r="10" />
      <path d="m9 12 2 2 4-4" />
    {:else}
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
      <path d="m9 12 2 2 4-4" />
    {/if}

  {:else if name === 'devices' || name === 'monitor' || name === 'smartphone'}
    <rect width="14" height="10" x="2" y="3" rx="2" />
    <line x1="9" x2="9" y1="13" y2="17" />
    <line x1="5" x2="13" y1="17" y2="17" />
    <rect width="6" height="10" x="16" y="11" rx="1" />

  {:else if name === 'dashboard' || name === 'grid'}
    <rect width="7" height="9" x="3" y="3" rx="1" />
    <rect width="7" height="5" x="14" y="3" rx="1" />
    <rect width="7" height="9" x="14" y="12" rx="1" />
    <rect width="7" height="5" x="3" y="16" rx="1" />

  {:else if name === 'sports_kabaddi' || name === 'matches' || name === 'swords' || name === 'gamepad'}
    <path d="M14.5 17.5 3 6V3h3l11.5 11.5" />
    <path d="m13 19 6 2 2-6-4.5-4.5" />
    <path d="m9.5 6.5 8 8" />
    <path d="m17.5 14.5 4-4" />

  {:else if name === 'casino' || name === 'wheel'}
    <circle cx="12" cy="12" r="10" />
    <circle cx="12" cy="12" r="3" />
    <line x1="12" x2="12" y1="2" y2="9" />
    <line x1="12" x2="12" y1="15" y2="22" />
    <line x1="2" x2="9" y1="12" y2="12" />
    <line x1="15" x2="22" y1="12" y2="12" />

  {:else if name === 'smart_toy' || name === 'bot' || name === 'psychology'}
    <rect width="16" height="12" x="4" y="8" rx="2" />
    <path d="M12 2v6" />
    <path d="M2 14h2" />
    <path d="M20 14h2" />
    <circle cx="9" cy="13" r="1" fill="currentColor" />
    <circle cx="15" cy="13" r="1" fill="currentColor" />
    <line x1="8" x2="16" y1="17" y2="17" />

  {:else if name === 'visibility' || name === 'eye'}
    <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z" />
    <circle cx="12" cy="12" r="3" />

  {:else if name === 'visibility_off' || name === 'eye_off'}
    <path d="M9.88 9.88a3 3 0 1 0 4.24 4.24" />
    <path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68" />
    <path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61" />
    <line x1="2" x2="22" y1="2" y2="22" />

  {:else if name === 'gavel'}
    <path d="m14 13-7.5 7.5a2.12 2.12 0 1 1-3-3L11 10" />
    <path d="m16 16 6-6" />
    <path d="m8 8 6-6" />
    <path d="m9 7 8 8" />
    <path d="m21 11-8-8" />

  {:else if name === 'insights' || name === 'analytics' || name === 'chart'}
    <polyline points="22 7 13.5 15.5 8.5 10.5 2 17" />
    <polyline points="16 7 22 7 22 13" />

  {:else if name === 'search'}
    <circle cx="11" cy="11" r="8" />
    <line x1="21" x2="16.65" y1="21" y2="16.65" />

  {:else if name === 'edit' || name === 'pencil'}
    <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
    <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />

  {:else if name === 'settings' || name === 'gear' || name === 'cog'}
    <circle cx="12" cy="12" r="3" />
    <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />

  {:else if name === 'close' || name === 'x'}
    <line x1="18" x2="6" y1="6" y2="18" />
    <line x1="6" x2="18" y1="6" y2="18" />

  {:else if name === 'add' || name === 'plus'}
    <line x1="12" x2="12" y1="5" y2="19" />
    <line x1="5" x2="19" y1="12" y2="12" />

  {:else if name === 'delete' || name === 'trash'}
    <path d="M3 6h18" />
    <path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6" />
    <path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2" />

  {:else if name === 'refresh'}
    <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
    <path d="M3 3v5h5" />
    <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16" />
    <path d="M16 21h5v-5" />

  {:else if name === 'tune' || name === 'sliders'}
    <line x1="4" x2="4" y1="21" y2="14" />
    <line x1="4" x2="4" y1="10" y2="3" />
    <line x1="12" x2="12" y1="21" y2="12" />
    <line x1="12" x2="12" y1="8" y2="3" />
    <line x1="20" x2="20" y1="21" y2="16" />
    <line x1="20" x2="20" y1="12" y2="3" />
    <line x1="1" x2="7" y1="14" y2="14" />
    <line x1="9" x2="15" y1="8" y2="8" />
    <line x1="17" x2="23" y1="16" y2="16" />

  {:else if name === 'table_view' || name === 'file_spreadsheet' || name === 'excel'}
    <rect width="18" height="18" x="3" y="3" rx="2" ry="2" />
    <line x1="3" x2="21" y1="9" y2="9" />
    <line x1="3" x2="21" y1="15" y2="15" />
    <line x1="9" x2="9" y1="3" y2="21" />
    <line x1="15" x2="15" y1="3" y2="21" />

  {:else if name === 'power_settings_new' || name === 'kill_switch'}
    <path d="M12 2v10" />
    <path d="M18.4 6.6a9 9 0 1 1-12.8 0" />

  {:else if name === 'campaign' || name === 'broadcast' || name === 'send'}
    {#if name === 'send'}
      <line x1="22" x2="11" y1="2" y2="13" />
      <polygon points="22 2 15 22 11 13 2 9 22 2" />
    {:else}
      <path d="m3 11 18-5v12L3 14v-3z" />
      <path d="M11.6 16.8a3 3 0 1 1-5.8-1.6" />
    {/if}

  {:else if name === 'widgets'}
    <rect width="7" height="7" x="3" y="3" rx="1" />
    <rect width="7" height="7" x="14" y="3" rx="1" />
    <rect width="7" height="7" x="14" y="14" rx="1" />
    <rect width="7" height="7" x="3" y="14" rx="1" />

  {:else if name === 'group' || name === 'people_alt'}
    <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
    <circle cx="9" cy="7" r="4" />
    <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
    <path d="M16 3.13a4 4 0 0 1 0 7.75" />

  {:else if name === 'sports_esports'}
    <line x1="6" x2="10" y1="12" y2="12" />
    <line x1="8" x2="8" y1="10" y2="14" />
    <line x1="15" x2="15.01" y1="13" y2="13" />
    <line x1="18" x2="18.01" y1="11" y2="11" />
    <rect width="20" height="12" x="2" y="6" rx="6" />

  {:else if name === 'person_add'}
    <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
    <circle cx="9" cy="7" r="4" />
    <line x1="19" x2="19" y1="8" y2="14" />
    <line x1="22" x2="16" y1="11" y2="11" />

  {:else if name === 'zoom_in'}
    <circle cx="11" cy="11" r="8" />
    <line x1="21" x2="16.65" y1="21" y2="16.65" />
    <line x1="11" x2="11" y1="8" y2="14" />
    <line x1="8" x2="14" y1="11" y2="11" />

  {:else if name === 'warning' || name === 'error_outline'}
    <path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z" />
    <line x1="12" x2="12" y1="9" y2="13" />
    <line x1="12" x2="12.01" y1="17" y2="17" />

  {:else if name === 'arrow_back' || name === 'arrow_left'}
    <line x1="19" y1="12" x2="5" y2="12" />
    <polyline points="12 19 5 12 12 5" />

  {:else if name === 'wifi'}
    <path d="M5 12.55a11 11 0 0 1 14.08 0" />
    <path d="M1.42 9a16 16 0 0 1 21.16 0" />
    <path d="M8.53 16.11a6 6 0 0 1 6.95 0" />
    <line x1="12" y1="20" x2="12.01" y2="20" />

  {:else if name === 'signal' || name === 'signal_cellular'}
    <line x1="18" y1="20" x2="18" y2="4" />
    <line x1="12" y1="20" x2="12" y2="9" />
    <line x1="6" y1="20" x2="6" y2="14" />

  {:else if name === 'battery' || name === 'battery_full'}
    <rect width="16" height="10" x="2" y="7" rx="2" ry="2" />
    <line x1="22" x2="22" y1="11" y2="13" />

  {:else if name === 'download' || name === 'file_download'}
    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
    <polyline points="7 10 12 15 17 10" />
    <line x1="12" x2="12" y1="15" y2="3" />

  {:else if name === 'archive' || name === 'zip' || name === 'folder_zip'}
    <polyline points="21 8 21 21 3 21 3 8" />
    <rect width="22" height="5" x="1" y="3" />
    <line x1="10" x2="14" y1="12" y2="12" />

  {:else if name === 'target' || name === 'task_alt' || name === 'assignment'}
    <circle cx="12" cy="12" r="10" />
    <circle cx="12" cy="12" r="6" />
    <circle cx="12" cy="12" r="2" />

  {:else if name === 'play' || name === 'play_arrow'}
    <polygon points="5 3 19 12 5 21 5 3" />

  {:else if name === 'trophy' || name === 'award'}
    <path d="M6 9H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h2" />
    <path d="M18 9h2a2 2 0 0 0 2-2V5a2 2 0 0 0-2-2h-2" />
    <path d="M4 3h16v6a8 8 0 0 1-16 0V3z" />
    <path d="M12 17v4" />
    <path d="M8 21h8" />

  {:else if name === 'calendar' || name === 'event'}
    <rect width="18" height="18" x="3" y="4" rx="2" ry="2" />
    <line x1="16" x2="16" y1="2" y2="6" />
    <line x1="8" x2="8" y1="2" y2="6" />
    <line x1="3" x2="21" y1="10" y2="10" />

  {:else if name === 'clock' || name === 'timer'}
    <circle cx="12" cy="12" r="10" />
    <polyline points="12 6 12 12 16 14" />

  {:else if name === 'pause'}
    <rect width="4" height="16" x="6" y="4" />
    <rect width="4" height="16" x="14" y="4" />

  {:else if name === 'dns' || name === 'server'}
    <rect width="20" height="8" x="2" y="2" rx="2" ry="2" />
    <rect width="20" height="8" x="2" y="14" rx="2" ry="2" />
    <line x1="6" x2="6.01" y1="6" y2="6" />
    <line x1="6" x2="6.01" y1="18" y2="18" />

  {:else if name === 'database'}
    <ellipse cx="12" cy="5" rx="9" ry="3" />
    <path d="M3 5V19A9 3 0 0 0 21 19V5" />
    <path d="M3 12A9 3 0 0 0 21 12" />

  {:else if name === 'credit_card'}
    <rect width="20" height="14" x="2" y="5" rx="2" />
    <line x1="2" x2="22" y1="10" y2="10" />

  {:else}
    <!-- Default fallback icon -->
    <circle cx="12" cy="12" r="10" />
    <line x1="12" x2="12" y1="8" y2="12" />
    <line x1="12" x2="12.01" y1="16" y2="16" />
  {/if}
</svg>
