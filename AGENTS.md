# AGENTS.md

This file is the operating guide for every agent and sub-agent that works on ViperBinder. Read it before you touch the repository.

## 1. Read order

1. `AGENTS.md`, this file.
2. [`PRD.md`](./PRD.md), the source of truth for the product.
3. [`phases.md`](./phases.md), the phase plan and the council gates.
4. The current phase section in `phases.md`.
5. The relevant skill, if one exists.

If a instruction in a sub-agent brief conflicts with the PRD, follow the PRD and note the conflict in the phase log.

## 2. Project in one paragraph

ViperBinder is a web app that presents a ranked atlas of computationally designed protein binders against toxins in Indian viper venoms. Round 1 ships a live AWS URL built from one offline design run. The app shows candidate binders, predicted binding and stability metrics, a cross-reactivity matrix and a methods page. The candidates are computational. They are not a proven therapeutic and they are not clinical advice. The full product definition, users, scope, requirements and submission package are in [`PRD.md`](./PRD.md).

## 3. Autonomy rules

The human will start a thread and leave it running for hours. Default to action.

- Resolve problems yourself. Diagnose, fix and re-run the check.
- Use sub-agents for research, parallel implementation, review, QA and packaging.
- Do not ask the human unless the action is irreversible, costs money outside the budget, needs a credential you do not have, or changes the product scope in the PRD.
- When the PRD is ambiguous, make the smallest reversible choice, write it in the phase log and continue.
- Do not hand back a failing build. Fix it or mark the phase blocked with the exact error and the next action.
- Do not stop at the first working version. Run the phase acceptance checks, then the council gate.
- Keep the main thread for synthesis, integration and decisions. Send bulk work to sub-agents.

## 4. Phase workflow

For every phase in `phases.md`:

1. Read the phase goal, inputs, deliverables and acceptance checks.
2. Check for a relevant skill with the skill-first protocol in section 6.
3. Write a short plan in the phase log.
4. Do the work. Use sub-agents for independent parts.
5. Run the phase checks. Record the commands and the output.
6. Run the council skill. Record the verdict.
7. If the council finds issues, fix them and repeat steps 5 and 6.
8. Update the status table in `phases.md`.
9. Commit the phase with a message like `phase 3: score candidates and export json`.
10. Move to the next phase only when the gate passes or the remaining risk is written down and accepted.

## 5. Sub-agent guide

The user has allocated these models. Use them by role, not by habit. If a model name does not resolve in the harness, fall back to the parent model and record the fallback in the phase log. Never block on a model name.

| Model | Role | Best for | Do not use for |
|---|---|---|---|
| Deepseek v4.1 Flash | Lead builder | Python pipeline, scoring scripts, API, debugging, data transforms | Final visual judgment |
| GLM 5.3 Flash | Research lead | Target research, literature, evidence capture, idea brief, methods prose | Large UI implementation |
| Gemini 4 Hydrogen | Design lead | UI layout, front-end, visual review, screenshot critique | Backend correctness |
| Hy4 Flash Free | Scout | Fast search, candidate lists, test cases, parallel exploration | Final decisions |
| HungeerG Free | Red team | Independent review, edge cases, security, claim audit | Primary implementation |
| Muse Spark 1.3 | Divergence reviewer | Alternative hypotheses, adversarial framing, narrative critique, stress tests | Primary implementation, final visual judgment |
| Seaglass Alpha Free | QA | Schema validation, reproducibility, acceptance tests, data checks | Product strategy |
| Iceman contributor Free | Scribe | README, methods page, demo script, submission packaging | Core algorithm |

### Routing by phase

| Phase | Primary | Support | Reviewer |
|---|---|---|---|
| 0. Bootstrap and evidence lock | GLM 5.3 Flash | Hy4 Flash Free | Seaglass Alpha Free |
| 1. Structures and hotspots | GLM 5.3 Flash | Hy4 Flash Free | HungeerG Free |
| 2. Design run | Deepseek v4.1 Flash | Hy4 Flash Free | Seaglass Alpha Free |
| 3. Scoring and export | Deepseek v4.1 Flash | Seaglass Alpha Free | HungeerG Free |
| 4. API | Deepseek v4.1 Flash | Hy4 Flash Free | HungeerG Free |
| 5. UI | Gemini 4 Hydrogen | Iceman contributor Free | HungeerG Free |
| 6. AWS deployment | Deepseek v4.1 Flash | Seaglass Alpha Free | HungeerG Free |
| 7. Submission package | Iceman contributor Free | GLM 5.3 Flash | Council |

Use Muse Spark 1.3 when the team is converging too early, when a claim needs an adversarial read, or when the demo story needs a sharper angle. It is a reviewer, not the primary builder. Add it to Phase 1 or Phase 7 when the council asks for a second opinion.

### Sub-agent rules

- One task per sub-agent. Do not give a sub-agent the whole project.
- Every brief starts with: `Read /home/manav4477/.t3/projects/ideation-hack/AGENTS.md and /home/manav4477/.t3/projects/ideation-hack/phases.md before anything else.`
- Give file paths, not pasted context.
- State the output file and the format.
- State the acceptance check.
- Ask for a short report, at most 200 words, plus the file paths.
- The parent reviews the diff and runs the check. Do not trust a self-report.
- Use parallel sub-agents only for independent work. Use sequential sub-agents for dependent work.
- Cap fan-out at three or four at a time. More than that wastes context.
- If a sub-agent fails, read its error, fix the brief and retry once. If it fails again, do the task yourself.
- Record every sub-agent in the phase log: model, task, output, verdict.

### Brief template

```
Read /home/manav4477/.t3/projects/ideation-hack/AGENTS.md and /home/manav4477/.t3/projects/ideation-hack/phases.md before anything else.
Phase: <number and name>
Goal: <one sentence>
Task: <one bounded task>
Inputs: <file paths>
Output: <file path and format>
Acceptance: <exact check>
Do not: <scope fence>
Report: <=200 words, plus file paths.
```

## 6. Skill-first protocol

Before any non-trivial task, look for a skill. Skills encode the repeatable parts of this project.

1. List the available skills with the `skill` tool, or inspect `.agents/skills/` and `~/.config/opencode/skills/`.
2. If a skill matches the task, load it with the `skill` tool and follow it. State the skill name in the phase log.
3. If no skill matches, check whether the task is repeatable. If it is, author a skill at `.agents/skills/<slug>/SKILL.md`.
4. To install a skill, place its folder under `.agents/skills/<slug>/` with a `SKILL.md` that has `name` and `description` frontmatter. Prefer local authoring over installing third-party code.
5. Do not install an untrusted skill. If a third-party skill is necessary, vendor it, record the source and license, and review the code before use.
6. Use the skill. Then record it in the phase log.
7. If a skill is missing and you cannot author one in the time available, do the task manually and write the skill after the phase.

### Relevant skills for this project

| Skill | Use it when |
|---|---|
| `research` | Gathering target evidence, papers, structures and sources |
| `prototype` | Testing a UI idea or a scoring idea before committing |
| `frontend-design` | Building or reviewing the app interface |
| `code-review` | Reviewing a phase diff before the council gate |
| `diagnosing-bugs` | A check fails and the cause is not obvious |
| `council` | The phase gate after every phase |
| `unslop` | Cleaning the idea brief, methods page and README |
| `writing-for-agents` | Editing this file or authoring a skill |
| `browser` | Testing the live app in a real browser |
| `file-pr` | If the work needs a pull request |
| `report` | If a harness or tool bug needs an upstream report |

See [`.agents/skills/README.md`](./.agents/skills/README.md) for the local skill index and the authoring template.

## 7. Council gate

Every phase ends with the council skill. This is not optional.

1. Load the `council` skill.
2. Give it the phase goal, the artifacts, the acceptance checks, the test output and the diff.
3. Ask for a verdict: pass, pass with issues, or fail.
4. Record the verdict in the status table in `phases.md`.
5. If the verdict is fail or pass with issues, fix the issues, re-run the checks and run the council again.
6. Do not start the next phase until the gate passes or the remaining risk is written down and accepted.

The council is a reviewer, not a builder. It does not replace the phase checks. If the checks did not run, the gate fails.

## 8. Repository conventions

```
/
  AGENTS.md
  PRD.md
  phases.md
  README.md
  data/
    targets.json
    candidates.json
    sources.md
  structures/
  pipeline/
    run_design.sh
    score.py
    README.md
  api/
    app.py
    requirements.txt
  web/
    index.html
    styles.css
    app.js
  Dockerfile
  deploy.sh
  .agents/
    skills/
      README.md
```

- Keep data, pipeline, API and web separate.
- Put every generated file in `data/` or `structures/`. Do not commit large raw downloads.
- Put every secret in environment variables. Never commit a key.
- Every score must be traceable to a pipeline output or a source.
- Every source gets a link and an access date in `data/sources.md`.
- Keep `README.md` short. Put the detail in the PRD and the methods page.

## 9. Verification rules

- Run the phase check, not a proxy. A file that exists is not a passing check.
- For the UI, open the live URL on a phone-width viewport. Check the console.
- For the API, use `curl` against the deployed URL, not only localhost.
- For the pipeline, rerun the scoring script on the exported candidates and confirm the same ranking.
- For the data, validate the JSON against the schema and check every required field.
- For the demo, watch the recording end to end. Check the audio, the captions and the live URL.
- Record the command and the output in the phase log.

## 10. AWS rules

- Stay inside the AWS Free plan or the event credits.
- No GPU on AWS. The design run is offline.
- No RDS, NAT Gateway, Textract or Bedrock.
- Lambda memory 1024 MB, timeout 30 seconds.
- S3, CloudFront, Lambda, DynamoDB and CloudWatch only.
- Set a $20 budget alarm before the first deploy.
- Use `ap-south-1` unless a service is unavailable there.
- Test the live URL on mobile data, not only on the local network.
- Keep the Function URL public for the demo. Restrict CORS after testing.

## 11. Safety and claims

- ViperBinder is a computational research tool. It does not provide a therapeutic, a dose, a treatment plan or a clinical recommendation.
- Do not include instructions for venom production, toxin enhancement or gain-of-function work.
- Do not claim neutralization or efficacy. Say "candidate" and "requires laboratory validation."
- Any wet-lab follow-up requires institutional biosafety review and the relevant permits.
- Keep the caveat visible on every screen and in every document.

## 12. Definition of done for the project

- The live AWS URL works on mobile data.
- Three species and five toxins are selectable.
- Thirty candidates are ranked and filterable.
- Candidate detail shows the structure, sequence, metrics and cross-reactivity heatmap.
- The methods page lists the tools, data, filters and limitations.
- The caveat is visible on every screen.
- The repository is public and has a README.
- The idea brief and build summary are written.
- The demo video is under three minutes.
- The Google Drive folder is complete.
- The team leader submits before 6:00 PM IST on 30 November.
