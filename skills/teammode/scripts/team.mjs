#!/usr/bin/env node
// team.mjs - the teammode controller CLI for Antigravity native teams.
// Thin argv dispatch over team-state.mjs and team-guide.mjs. Zero external dependencies.
//
//   node "<skill-root>/scripts/team.mjs" init          --name "<team>" --session-name "<sess>" [--session <id>] [--leader-id <conv_id>] [--worktree] [--base-branch dev]
//   node "<skill-root>/scripts/team.mjs" add-member    --team <id> --id A --name "<short role>" [--agent-type sisyphus-junior] --focus "<part/ownership/perspective>" --lens area|ownership|perspective --deliverable "<...>" [--branch <b>]
//   node "<skill-root>/scripts/team.mjs" bind-agent    --team <id> --id A --agent-id <subagent_conv_id> [--cwd <path>] [--worktree-path <path>]
//   node "<skill-root>/scripts/team.mjs" member-prompt --team <id> --id A
//   node "<skill-root>/scripts/team.mjs" set-status    --team <id> --id A --status reported|blocked|active|archived [--note "<...>"]
//   node "<skill-root>/scripts/team.mjs" worktree-add  --team <id> --id A [--base-branch <branch>]
//   node "<skill-root>/scripts/team.mjs" worktree-remove --team <id> --id A [--force]
//   node "<skill-root>/scripts/team.mjs" integrate     --team <id> [--id A]
//   node "<skill-root>/scripts/team.mjs" archive       --team <id> [--id A] [--note "<...>"]
//   node "<skill-root>/scripts/team.mjs" delete        --team <id> [--force]
//   node "<skill-root>/scripts/team.mjs" status        --team <id>
//   node "<skill-root>/scripts/team.mjs" guide         --team <id>

import { randomUUID } from "node:crypto";
import { realpathSync } from "node:fs";
import { rm } from "node:fs/promises";
import { fileURLToPath, pathToFileURL } from "node:url";
import { buildGuide, buildMemberPrompt } from "./team-guide.mjs";
import {
	addMember,
	archive,
	assertSafeTeamDir,
	bindAgent,
	buildTeam,
	clearMemberWorktree,
	ensureTeamDir,
	isUnderstaffed,
	MIN_MEMBERS,
	readTeam,
	setMemberStatus,
	setMemberWorktree,
	teamExists,
	withTeamLock,
	writeGuideAtomic,
	writeTeamAtomic,
} from "./team-state.mjs";
import { DEFAULT_TEAM_TRANSPORT, parseTeamTransport } from "./team-transport.mjs";
import { addMemberWorktree, integrateMemberBranch, removeMemberWorktree } from "./team-worktree.mjs";

function parseFlags(args) {
	const flags = { _: [] };
	for (let i = 0; i < args.length; i++) {
		const arg = args[i];
		if (!arg.startsWith("--")) {
			flags._.push(arg);
			continue;
		}
		const key = arg.slice(2);
		const next = args[i + 1];
		if (next === undefined || next.startsWith("--")) {
			flags[key] = true;
		} else {
			flags[key] = next;
			i++;
		}
	}
	return flags;
}

function requireFlag(flags, name) {
	const value = flags[name];
	if (value === undefined || value === true) throw new Error(`missing required flag --${name}`);
	return value;
}

async function loadTeam(cwd, sessionId) {
	const dir = await assertSafeTeamDir(cwd, sessionId);
	return { dir, team: await readTeam(dir) };
}

function memberOrThrow(team, id) {
	const member = team.members.find((m) => m.id === id);
	if (!member) throw new Error(`no member with id "${id}"`);
	return member;
}

async function persist(team, dir) {
	await writeTeamAtomic(team, dir);
	await writeGuideAtomic(team, buildGuide(team), dir);
}

async function mutateTeam(cwd, sessionId, command, fn) {
	const dir = await assertSafeTeamDir(cwd, sessionId);
	return withTeamLock(dir, command, async () => {
		const team = await readTeam(dir);
		return fn(team, dir);
	});
}

const handlers = {
	async init(cwd, flags) {
		const teamName = requireFlag(flags, "name");
		const sessionName = requireFlag(flags, "session-name");
		const transport = parseTeamTransport(flags.transport === undefined ? DEFAULT_TEAM_TRANSPORT : flags.transport);
		const sessionId = typeof flags.session === "string" ? flags.session : `team-${randomUUID().slice(0, 8)}`;
		const leaderId = typeof flags["leader-id"] === "string" ? flags["leader-id"] : null;
		const dir = await ensureTeamDir(cwd, sessionId);
		await withTeamLock(dir, "init", async () => {
			if (await teamExists(dir)) {
				const existing = await readTeam(dir);
				if (flags.transport !== undefined && existing.transport !== transport) {
					throw new Error(
						`team "${sessionId}" already exists with transport "${existing.transport}" - transport is immutable`,
					);
				}
				process.stdout.write(`exists: ${dir} (transport: ${existing.transport}; left untouched; re-init is a safe no-op)\n`);
				return;
			}
			const team = buildTeam({
				teamName,
				sessionName,
				sessionId,
				leaderId,
				dir,
				transport,
				worktreeEnabled: flags.worktree === true,
				baseBranch: typeof flags["base-branch"] === "string" ? flags["base-branch"] : "dev",
			});
			await persist(team, dir);
			process.stdout.write(`created: ${dir} (transport: ${team.transport})\n`);
			process.stdout.write(`team.json + guide.md written; artifacts/ ready. session id: ${sessionId}\n`);
			process.stdout.write(`next: add-member --team ${sessionId} --id A --name "<short role>" --focus "<part/ownership/perspective>" --lens area|ownership|perspective --deliverable "<...>"\n`);
		});
	},

	async "add-member"(cwd, flags) {
		const sessionId = requireFlag(flags, "team");
		const memberId = requireFlag(flags, "id").trim();
		const memberInput = {
			id: memberId,
			name: typeof flags.name === "string" ? flags.name : null,
			agentType: typeof flags["agent-type"] === "string" ? flags["agent-type"] : "sisyphus-junior",
			focus: requireFlag(flags, "focus"),
			lens: requireFlag(flags, "lens"),
			deliverable: typeof flags.deliverable === "string" ? flags.deliverable : "",
			branch: typeof flags.branch === "string" ? flags.branch : null,
		};
		const { team, member } = await mutateTeam(cwd, sessionId, "add-member", async (team, dir) => {
			addMember(team, memberInput);
			await persist(team, dir);
			return { team, member: team.members.find((m) => m.id === memberId) };
		});
		process.stdout.write(
			`added member ${memberId} to team ${sessionId}.\n\nSpawn with invoke_subagent(TypeName="${member.agentType}", Role="${member.name}", Prompt=<below>), then run bind-agent --team ${sessionId} --id ${memberId} --agent-id <returned_id>:\n---\n${buildMemberPrompt(team, memberId)}\n---\n`,
		);
	},

	async "bind-agent"(cwd, flags) {
		const sessionId = requireFlag(flags, "team");
		const input = {
			id: requireFlag(flags, "id"),
			agentId: requireFlag(flags, "agent-id"),
			cwd: typeof flags.cwd === "string" ? flags.cwd : null,
			worktreePath: typeof flags["worktree-path"] === "string" ? flags["worktree-path"] : null,
		};
		await mutateTeam(cwd, sessionId, "bind-agent", async (team, dir) => {
			bindAgent(team, input);
			await persist(team, dir);
		});
		process.stdout.write(`bound member ${flags.id} to subagent ${flags["agent-id"]}.\n`);
	},

	async "member-prompt"(cwd, flags) {
		const sessionId = requireFlag(flags, "team");
		const { team } = await loadTeam(cwd, sessionId);
		process.stdout.write(`${buildMemberPrompt(team, requireFlag(flags, "id"))}\n`);
	},

	async "set-status"(cwd, flags) {
		const sessionId = requireFlag(flags, "team");
		const input = {
			id: requireFlag(flags, "id"),
			status: requireFlag(flags, "status"),
			note: typeof flags.note === "string" ? flags.note : "",
		};
		await mutateTeam(cwd, sessionId, "set-status", async (team, dir) => {
			setMemberStatus(team, input);
			await persist(team, dir);
		});
		process.stdout.write(`member ${flags.id} -> ${flags.status}\n`);
	},

	async "worktree-add"(cwd, flags) {
		const sessionId = requireFlag(flags, "team");
		const memberId = requireFlag(flags, "id");
		const baseBranch = typeof flags["base-branch"] === "string" ? flags["base-branch"] : null;
		const { member, result } = await mutateTeam(cwd, sessionId, "worktree-add", async (team, dir) => {
			const member = memberOrThrow(team, memberId);
			const result = addMemberWorktree(cwd, team, member, { baseBranch });
			setMemberWorktree(team, { id: member.id, path: result.path, branch: result.branch });
			await persist(team, dir);
			return { team, member, result };
		});
		const note = result.created ? "" : " (already exists)";
		const followUp = member.agentId
			? `\nMember subagent: ${member.agentId}\nNotify via send_message(Recipient="${member.agentId}", Message="Work inside worktree: ${result.path}")`
			: `\nMember subagent is not spawned yet; include this worktree path in its invoke_subagent Prompt, then run bind-agent.`;
		process.stdout.write(
			`worktree for member ${member.id}${note}: ${result.path} on branch ${result.branch} (off ${result.base}).${followUp}\n`,
		);
	},

	async "worktree-remove"(cwd, flags) {
		const sessionId = requireFlag(flags, "team");
		const memberId = requireFlag(flags, "id");
		const force = flags.force === true;
		const member = await mutateTeam(cwd, sessionId, "worktree-remove", async (team, dir) => {
			const member = memberOrThrow(team, memberId);
			removeMemberWorktree(cwd, team, member, { force });
			clearMemberWorktree(team, { id: member.id });
			await persist(team, dir);
			return member;
		});
		process.stdout.write(`removed worktree for member ${member.id}\n`);
	},

	async integrate(cwd, flags) {
		const sessionId = requireFlag(flags, "team");
		const { team } = await loadTeam(cwd, sessionId);
		const targets = typeof flags.id === "string" ? [memberOrThrow(team, flags.id)] : team.members.filter((m) => m.worktree?.branch);
		if (targets.length === 0) throw new Error("no member has a worktree branch to integrate; run worktree-add first");
		for (const member of targets) {
			const result = integrateMemberBranch(cwd, member.worktree.branch);
			if (!result.merged) {
				if (result.conflicts.length > 0) {
					process.stdout.write(`member ${member.id} (${member.worktree.branch}): CONFLICT into ${result.into}\n`);
					throw new Error(
						`merge conflict integrating member ${member.id} (branch ${member.worktree.branch}). Resolve the conflict, commit the merge, then re-run integrate. Conflicting files: ${result.conflicts.join(", ")}`,
					);
				}
				process.stdout.write(`member ${member.id} (${member.worktree.branch}): could not start merge into ${result.into}\n`);
				throw new Error(
					`could not integrate member ${member.id} (branch ${member.worktree.branch}): ${result.message || "git merge failed; see git status"}`,
				);
			}
			process.stdout.write(`member ${member.id} (${member.worktree.branch}): merged into ${result.into}\n`);
		}
		process.stdout.write(`integrated ${targets.length} member branch(es) with merge commits\n`);
	},

	async archive(cwd, flags) {
		const sessionId = requireFlag(flags, "team");
		const input = {
			id: typeof flags.id === "string" ? flags.id : null,
			note: typeof flags.note === "string" ? flags.note : "",
		};
		await mutateTeam(cwd, sessionId, "archive", async (team, dir) => {
			archive(team, input);
			await persist(team, dir);
			return team;
		});
		const msg = flags.id
			? `archived member ${flags.id} in team state (kill active subagent via manage_subagents / manage_task if still running)\n`
			: `archived team ${sessionId} in team state (kill active subagents via manage_subagents / manage_task)\n`;
		process.stdout.write(msg);
	},

	async delete(cwd, flags) {
		const sessionId = requireFlag(flags, "team");
		const dir = await assertSafeTeamDir(cwd, sessionId);
		await withTeamLock(dir, "delete", async () => {
			const team = await readTeam(dir);
			const active = team.members.filter((m) => m.status !== "archived");
			if (flags.force !== true && (team.status !== "archived" || active.length > 0)) {
				throw new Error(
					`refused: team "${sessionId}" is not archived or still has ${active.length} active member(s). Archive first, or pass --force to delete anyway.`,
				);
			}
			await rm(dir, { recursive: true, force: true });
		});
		process.stdout.write(`deleted team state: ${dir}\n`);
	},

	async status(cwd, flags) {
		const sessionId = requireFlag(flags, "team");
		const { team } = await loadTeam(cwd, sessionId);
		process.stdout.write(
			`Team ${team.teamName} [${team.status}] - transport=${team.transport} - leader: main session - ${team.members.length} member(s)\n`,
		);
		for (const m of team.members) {
			const endpoint = m.agentId ? ` agent=${m.agentId}` : "";
			process.stdout.write(`  ${m.id} (${m.lens}, ${m.agentType}) ${m.focus} -> ${m.deliverable || "(no deliverable)"} [${m.status}]${endpoint}${m.cwd ? ` cwd=${m.cwd}` : ""}\n`);
		}
		if (isUnderstaffed(team)) {
			process.stdout.write(
				`WARNING: a team needs at least ${MIN_MEMBERS} members; this team has ${team.members.length}. A single-member team is not a team - add another distinct slice or use a single subagent.\n`,
			);
		}
	},

	async guide(cwd, flags) {
		const sessionId = requireFlag(flags, "team");
		const guidePath = await mutateTeam(cwd, sessionId, "guide", async (team, dir) => {
			await writeGuideAtomic(team, buildGuide(team), dir);
			return team.paths.guide;
		});
		process.stdout.write(`${guidePath}\n`);
	},
};

async function main() {
	const [subcommand, ...rest] = process.argv.slice(2);
	const handler = handlers[subcommand];
	if (!handler) {
		throw new Error(`unknown subcommand "${subcommand ?? ""}" - expected one of: ${Object.keys(handlers).join(", ")}`);
	}
	await handler(process.cwd(), parseFlags(rest));
}

function isInvokedAsScript() {
	const entry = process.argv[1];
	if (!entry) return false;
	try {
		return realpathSync(fileURLToPath(import.meta.url)) === realpathSync(entry);
	} catch {
		return import.meta.url === pathToFileURL(entry).href;
	}
}

if (isInvokedAsScript()) {
	await main().catch((error) => {
		process.stderr.write(`${error instanceof Error ? error.message : String(error)}\n`);
		process.exit(1);
	});
}
