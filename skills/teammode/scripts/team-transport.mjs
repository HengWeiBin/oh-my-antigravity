// team-transport.mjs - transport identity for Antigravity native teammode state.
//
// Antigravity teams run natively via `invoke_subagent`, `send_message`, and
// `manage_subagents` / `manage_task`. Members are addressed by their subagent
// conversation ID (`agentId`). Zero external dependencies (node builtins only).

export const TEAM_SCHEMA_VERSION = 4;
export const TEAM_TRANSPORTS = ["antigravity"];
export const DEFAULT_TEAM_TRANSPORT = "antigravity";

export function parseTeamTransport(value = DEFAULT_TEAM_TRANSPORT) {
	if (!TEAM_TRANSPORTS.includes(value)) {
		throw new Error(`invalid transport "${value}" - use one of: ${TEAM_TRANSPORTS.join(", ")}`);
	}
	return value;
}

export function isAntigravity(team) {
	return team?.transport === "antigravity";
}

export function assertTransport(team, transport, operation) {
	if (team?.transport !== transport) {
		throw new Error(`${operation} is only valid on ${transport} teams; this team's transport is "${team?.transport}"`);
	}
}
