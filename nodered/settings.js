// Node-RED settings for the greenhouse dashboard (local lab: no admin auth).
// TEAM_ID / MQTT_HOST come from the container environment; flows use them as ${TEAM_ID} / ${MQTT_HOST}.
module.exports = {
    flowFile: 'flows.json',
    flowFilePretty: true,
    uiPort: process.env.PORT || 1880,
    credentialSecret: false,
    diagnostics: { enabled: false, ui: false },
    runtimeState: { enabled: false, ui: false },
    telemetry: { enabled: false },
    logging: { console: { level: "info", metrics: false, audit: false } },
    exportGlobalContextKeys: false,
    externalModules: {},
    editorTheme: {
        projects: { enabled: false },
        palette: { editable: false },
        tours: false
    },
    functionGlobalContext: {
        teamId: process.env.TEAM_ID || 'gh-change-me'
    }
};
