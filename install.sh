#!/usr/bin/env bash
#
# Copyright 2026 Ankit Agarwal
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# Install generated Claude Code / Codex packages; no Python needed at install time.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET=all
SCOPE=project
ACTION=install
REUSE=false
PREFIX="${HOME}"
PROJECT="${PWD}"
CUSTOM_PREFIX=false
CUSTOM_PROJECT=false
STATE_SOURCE=auto
ASSUME_YES=false
ROLES=(penny aria dave remy tess)
LEGACY=(fenny disha parminder david dev harpreet murat)
SOURCES=()
DESTINATIONS=()
HOSTS=()

usage() {
  cat <<'USAGE'
AI Scrum Team installer
Usage: ./install.sh [--target auto|claude|codex|all] [--scope auto|user|project]
                    [--project DIRECTORY] [--prefix DIRECTORY]
                    [--update|--reuse|--uninstall|--status] [--yes]
                    [--state-source claude|codex] [--version|--help]

Default: install both Claude and Codex in the selected project
(--target all --scope project). No user-level installation is changed.
With --target auto: maintain detected scrum installations for either/both hosts;
if none exist, install Claude for backward compatibility. Use --target all
when adding both hosts. Empty host directories do not count as installations.
With --scope auto: reuse each host's project install first, then user install.
A new host uses project scope if either host already has a project install;
otherwise it uses user scope. Explicit --scope overrides this selection.
Project defaults to the current Git root, or current directory outside Git.
--prefix stages user installs under a home-like directory; it does not change
--project. Without --prefix, Codex agents honor CODEX_HOME.
Matching files are reused. Changed files are backed up before updating.
--reuse also keeps differing installed files and fills missing package files.
--status reports detection and the plan without writing anything.
Install reuses shared .scrum, or moves a single legacy .claude/scrum or
.codex/scrum into it. Competing legacy states require --state-source; the other
is preserved, never merged. Uninstall never changes project runtime data.
ChatGPT package: generated/chatgpt/ai-scrum-team (not published/installed).
USAGE
}

value_error() { echo "$1" >&2; exit 2; }
while [[ $# -gt 0 ]]; do
  case "$1" in
    --target|--scope|--project|--prefix|--state-source)
      [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || value_error "Missing value for $1"
      case "$1" in
        --target) TARGET="$2" ;;
        --scope) SCOPE="$2" ;;
        --project) PROJECT="$2"; CUSTOM_PROJECT=true ;;
        --prefix) PREFIX="$2"; CUSTOM_PREFIX=true ;;
        --state-source) STATE_SOURCE="$2" ;;
      esac
      shift 2 ;;
    --update) ACTION=install; REUSE=false; shift ;;
    --reuse) ACTION=install; REUSE=true; shift ;;
    --uninstall) ACTION=uninstall; shift ;;
    --status) ACTION=status; shift ;;
    --yes) ASSUME_YES=true; shift ;;
    --version) cat "${SCRIPT_DIR}/VERSION"; exit 0 ;;
    --help|-h) usage; exit 0 ;;
    *) value_error "Unknown option: $1" ;;
  esac
done
case "${TARGET}" in auto|claude|codex|all) ;; *) value_error "Invalid target: ${TARGET}" ;; esac
case "${SCOPE}" in auto|user|project) ;; *) value_error "Invalid scope: ${SCOPE}" ;; esac
case "${STATE_SOURCE}" in auto|claude|codex) ;; *) value_error "Invalid state source: ${STATE_SOURCE}" ;; esac
[[ -d "${PROJECT}" ]] || value_error "Project directory not found: ${PROJECT}"
if [[ "${CUSTOM_PROJECT}" == false ]] && command -v git >/dev/null 2>&1; then
  PROJECT="$(git -C "${PROJECT}" rev-parse --show-toplevel 2>/dev/null || printf '%s' "${PROJECT}")"
fi
PROJECT="$(cd "${PROJECT}" && pwd -P)"
[[ "${PREFIX}" == /* ]] || PREFIX="${PWD}/${PREFIX}"
USER_CODEX="${PREFIX}/.codex"
if [[ "${CUSTOM_PREFIX}" == false ]]; then USER_CODEX="${CODEX_HOME:-${USER_CODEX}}"; fi

# Detect this team's files, not just another tool's .claude/.codex directory.
has_claude() {
  local base="$1" role
  [[ -e "${base}/skills/john/SKILL.md" || -L "${base}/skills/john/SKILL.md" ]] && return 0
  for role in john "${ROLES[@]}" "${LEGACY[@]}"; do
    [[ -e "${base}/agents/${role}.md" || -L "${base}/agents/${role}.md" ]] && return 0
  done
  return 1
}
has_codex() {
  local base="$1" skills="$2" role
  [[ -e "${skills}/john/SKILL.md" || -L "${skills}/john/SKILL.md" ]] && return 0
  for role in "${ROLES[@]}"; do
    [[ -e "${base}/agents/ai-scrum-${role}.toml" || -L "${base}/agents/ai-scrum-${role}.toml" ]] && return 0
    [[ -e "${skills}/john/references/${role}.md" || -L "${skills}/john/references/${role}.md" ]] && return 0
  done
  return 1
}
CLAUDE_PROJECT=false CLAUDE_USER=false CODEX_PROJECT=false CODEX_USER=false
if has_claude "${PROJECT}/.claude"; then CLAUDE_PROJECT=true; fi
if has_claude "${PREFIX}/.claude"; then CLAUDE_USER=true; fi
if has_codex "${PROJECT}/.codex" "${PROJECT}/.agents/skills"; then CODEX_PROJECT=true; fi
if has_codex "${USER_CODEX}" "${PREFIX}/.agents/skills"; then CODEX_USER=true; fi
printf 'Detected Claude scrum files: project=%s user=%s\n' "${CLAUDE_PROJECT}" "${CLAUDE_USER}"
printf 'Detected Codex scrum files: project=%s user=%s\n' "${CODEX_PROJECT}" "${CODEX_USER}"
echo "Project state root: ${PROJECT}"

if [[ "${TARGET}" == auto ]]; then
  # Explicit scope limits which existing installs automatic selection maintains.
  if [[ "${SCOPE}" != user && "${CLAUDE_PROJECT}" == true ]] || [[ "${SCOPE}" != project && "${CLAUDE_USER}" == true ]]; then HOSTS+=(claude); fi
  if [[ "${SCOPE}" != user && "${CODEX_PROJECT}" == true ]] || [[ "${SCOPE}" != project && "${CODEX_USER}" == true ]]; then HOSTS+=(codex); fi
  if [[ ${#HOSTS[@]} -eq 0 && "${ACTION}" != uninstall ]]; then HOSTS=(claude); fi
elif [[ "${TARGET}" == all ]]; then HOSTS=(claude codex)
else HOSTS=("${TARGET}")
fi

add_file() {
  SOURCES+=("${SCRIPT_DIR}/generated/$1")
  DESTINATIONS+=("$2")
}
CLAUDE_DEST=""
for host in "${HOSTS[@]}"; do
  selected_scope="${SCOPE}"
  if [[ "${SCOPE}" == auto ]]; then
    if [[ "${host}" == claude ]]; then local_found="${CLAUDE_PROJECT}"; user_found="${CLAUDE_USER}"
    else local_found="${CODEX_PROJECT}"; user_found="${CODEX_USER}"; fi
    if [[ "${local_found}" == true ]]; then selected_scope=project
    elif [[ "${user_found}" == true ]]; then selected_scope=user
    elif [[ "${CLAUDE_PROJECT}" == true || "${CODEX_PROJECT}" == true ]]; then selected_scope=project
    else selected_scope=user; fi
    if [[ "${local_found}" == true && "${user_found}" == true ]]; then
      echo "${host}: using project installation; user installation remains untouched."
    fi
  fi
  echo "Plan: ${ACTION} ${host} (${selected_scope} scope)"
  if [[ "${selected_scope}" == project ]]; then
    base="${PROJECT}/.${host}"; skills="${PROJECT}/.agents/skills"
  else
    base="${PREFIX}/.claude"; skills="${PREFIX}/.agents/skills"
    [[ "${host}" != codex ]] || base="${USER_CODEX}"
  fi
  if [[ "${host}" == claude ]]; then
    CLAUDE_DEST="${base}"
    for role in john "${ROLES[@]}"; do add_file "claude/agents/${role}.md" "${base}/agents/${role}.md"; done
    add_file "claude/skills/john/SKILL.md" "${base}/skills/john/SKILL.md"
    skills="${base}/skills"
  else
    for role in "${ROLES[@]}"; do
      add_file "codex/agents/ai-scrum-${role}.toml" "${base}/agents/ai-scrum-${role}.toml"
      add_file "codex/skills/john/references/${role}.md" "${skills}/john/references/${role}.md"
    done
    add_file "codex/skills/john/SKILL.md" "${skills}/john/SKILL.md"
  fi
  add_file "${host}/skills/john/references/coordinator.md" "${skills}/john/references/coordinator.md"
  add_file "${host}/skills/john/references/engineering.md" "${skills}/john/references/engineering.md"
  for helper in policy.py engineering.py investigation.py orientation.py team.py knowledge.py dispatch.py dashboard.py dashboard.html plan.py coordinator.py; do
    add_file "${host}/skills/john/scripts/${helper}" "${skills}/john/scripts/${helper}"
  done
  add_file "${host}/skills/john/references/package.json" "${skills}/john/references/package.json"
done

# Decide state migration before any writes. Never merge two historical states.
STATE_DEST="${PROJECT}/.scrum"
MIGRATE_FROM=""
STATE_ERROR=""
STATE_PATHS=("${STATE_DEST}" "${PROJECT}/.claude/scrum" "${PROJECT}/.codex/scrum")
if [[ "${ACTION}" != uninstall ]]; then
  for state in "${STATE_PATHS[@]}"; do
    if [[ -L "${state}" || ( -e "${state}" && ! -d "${state}" ) ]]; then
      STATE_ERROR="State path must be a real directory: ${state}"
    fi
  done
  if [[ -d "${STATE_DEST}" ]]; then
    echo "Reuse shared state: ${STATE_DEST}"
    for state in "${STATE_PATHS[@]:1}"; do
      [[ ! -d "${state}" ]] || echo "Preserve separate legacy state (not merged): ${state}"
    done
    if [[ "${STATE_SOURCE}" != auto ]]; then
      STATE_ERROR="Shared .scrum already exists; --state-source cannot replace it. Re-run without --state-source to reuse it."
    fi
  elif [[ "${STATE_SOURCE}" != auto ]]; then
    MIGRATE_FROM="${PROJECT}/.${STATE_SOURCE}/scrum"
    [[ -d "${MIGRATE_FROM}" ]] || STATE_ERROR="Selected legacy state does not exist: ${MIGRATE_FROM}"
  elif [[ -d "${PROJECT}/.claude/scrum" && -d "${PROJECT}/.codex/scrum" ]]; then
    STATE_ERROR="Both legacy state trees exist. Choose --state-source claude or --state-source codex; the other will be preserved."
  elif [[ -d "${PROJECT}/.claude/scrum" ]]; then MIGRATE_FROM="${PROJECT}/.claude/scrum"
  elif [[ -d "${PROJECT}/.codex/scrum" ]]; then MIGRATE_FROM="${PROJECT}/.codex/scrum"
  else echo 'No existing scrum state; John will initialize it.'
  fi
  [[ -z "${MIGRATE_FROM}" ]] || echo "State migration: ${MIGRATE_FROM} -> ${STATE_DEST}"
fi

# Validate the complete requested package before touching any destination.
for i in "${!SOURCES[@]}"; do
  [[ -f "${SOURCES[$i]}" ]] || { echo "Missing generated file: ${SOURCES[$i]}; run python3 scripts/build.py" >&2; exit 1; }
  dest="${DESTINATIONS[$i]}"
  if [[ -L "${dest}" || ( -e "${dest}" && ! -f "${dest}" ) ]]; then
    echo "Refusing to replace non-regular destination: ${dest}" >&2; exit 1
  fi
  if [[ ! -f "${dest}" ]]; then echo "Missing: ${dest}"
  elif cmp -s -- "${SOURCES[$i]}" "${dest}"; then echo "Matching: ${dest}"
  else echo "Different: ${dest}"; fi
done
if [[ -n "${STATE_ERROR}" ]]; then echo "${STATE_ERROR}" >&2; exit 1; fi
[[ "${ACTION}" != status ]] || exit 0

backup() {
  local saved
  saved="$(mktemp "$1.bak.XXXXXXXX")"
  cp -p -- "$1" "${saved}"
  echo "Backed up $1 to ${saved}"
}

if [[ "${ACTION}" == uninstall ]]; then
  [[ ${#DESTINATIONS[@]} -gt 0 ]] || { echo 'No scrum installation detected in the selected scope.'; exit 0; }
  if [[ "${ASSUME_YES}" != true ]]; then
    printf 'Remove the planned AI Scrum Team installation(s)? [y/N] '
    read -r answer || answer=n
    [[ "${answer}" == y || "${answer}" == Y ]] || { echo 'Uninstall cancelled'; exit 0; }
  fi
  for i in "${!SOURCES[@]}"; do
    dest="${DESTINATIONS[$i]}"
    if [[ -f "${dest}" ]]; then
      if ! cmp -s -- "${SOURCES[$i]}" "${dest}"; then backup "${dest}"; fi
      rm -- "${dest}"
      echo "Removed ${dest}"
    fi
  done
else
  for i in "${!SOURCES[@]}"; do
    src="${SOURCES[$i]}" dest="${DESTINATIONS[$i]}"
    if [[ -f "${dest}" ]] && { [[ "${REUSE}" == true ]] || cmp -s -- "${src}" "${dest}"; }; then
      echo "Reused ${dest}"
      continue
    fi
    mkdir -p -- "$(dirname "${dest}")"
    if [[ -f "${dest}" ]]; then backup "${dest}"; fi
    staged="$(mktemp "${dest}.tmp.XXXXXXXX")"
    cp -- "${src}" "${staged}"
    chmod 644 "${staged}"
    mv -- "${staged}" "${dest}"
    echo "Installed ${dest}"
  done
fi

if [[ -n "${CLAUDE_DEST}" ]]; then
  for role in "${LEGACY[@]}"; do
    legacy="${CLAUDE_DEST}/agents/${role}.md"
    if [[ -f "${legacy}" && ! -L "${legacy}" ]]; then
      if [[ "${ACTION}" == install && "${REUSE}" == true ]]; then
        echo "Reused legacy definition: ${legacy} (use --update to retire old names)"
        continue
      fi
      backup "${legacy}"
      rm -- "${legacy}"
    fi
  done
fi

if [[ "${ACTION}" == install ]]; then
  if [[ -n "${MIGRATE_FROM}" ]]; then
    # Recheck before moving; installs and running John sessions must be serialized.
    [[ ! -e "${STATE_DEST}" && ! -L "${STATE_DEST}" ]] || { echo 'State appeared during install; migration cancelled.' >&2; exit 1; }
    mv -- "${MIGRATE_FROM}" "${STATE_DEST}"
    echo "Migrated state to ${STATE_DEST}"
    for state in "${STATE_PATHS[@]:1}"; do
      [[ ! -d "${state}" ]] || echo "Preserved other legacy state: ${state}"
    done
  fi
  for pair in fenny:john disha:penny parminder:aria david:dave dev:dave harpreet:remy murat:tess; do
    old="${STATE_DEST}/memory/.${pair%%:*}.md"
    new="${STATE_DEST}/memory/.${pair##*:}.md"
    if [[ -f "${old}" && ! -L "${old}" ]]; then
      if [[ -e "${new}" || -L "${new}" ]]; then echo "Preserved memory collision: ${old} and ${new}"
      else mv -- "${old}" "${new}"; echo "Migrated ${old} to ${new}"; fi
    fi
  done
  [[ -z "${CLAUDE_DEST}" ]] || echo 'Claude Code: invoke /john in the main conversation; do not select John via /agents.'
  for host in "${HOSTS[@]}"; do
    [[ "${host}" != codex ]] || echo 'Codex: select the john skill (CLI: $john). Restart the session if new agents are not discovered.'
  done
fi
