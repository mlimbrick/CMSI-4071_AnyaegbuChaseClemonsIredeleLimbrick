# 4.0 Software Development Plan

CMSI 4071 Senior Project I · m4rk3t · Fall 2026

## 4.1 Plan introduction

The project delivers a browser marketplace for LMU students. The semester plan prioritizes the end-to-end workflow from account verification and vendor setup through service discovery, booking, and review. The schedule below consolidates the original plan for the final delivery. It records planned milestones and repository evidence.

### 4.1.1 Project deliverables

The [SDL index](../README.md#software-development-library) links the proposal, requirements, architecture and detailed design, test plans, poster, status reports, user manual, and final report. The software delivery consists of the frontend, backend, dependency manifests, and repeatable local launch and test procedures.

## 4.2 Project resources

### 4.2.1 Hardware resources

Development uses team laptops. A desktop browser and a phone-sized browser viewport are used to check responsive layouts. A local demo requires one computer with a browser and enough space for dependencies, build output, and the SQLite database. Team laptops and a projector are listed for presentations in the baseline resource table.

### 4.2.2 Software resources

Use Git and GitHub for source control and deliverables, Node.js and npm for React, TypeScript, and Vite, and Python for FastAPI, SQLAlchemy, and tests. SQLite is the default database. The optional hosted path uses Docker and Render, with SMTP for real mail. The [manual](../campus-marketplace/README.md) specifies the setup and test commands.

## 4.3 Project organization

The original task/resource assignments group requirements and design, account and marketplace implementation, testing, deployment, and documentation. Use the owners in the [baseline schedule, §4.4.2](Campus_Marketplace_Requirements_and_Initial_Schedule.pdf#page=4) to identify workstream leads. Team members share review, integration testing, demonstration, and status reporting. GitHub contains the code and SDL. The written status reports record progress during the semester.

## 4.4 Project schedule

### 4.4.1 Gantt chart

The [original Gantt chart](Campus_Marketplace_Requirements_and_Initial_Schedule.pdf#page=4) gives the week-by-week baseline. The release milestones are summarized here by phase.

| Planned weeks | Workstream | Completion evidence |
| --- | --- | --- |
| 1–5 | Proposal, requirements, and initial schedule | Proposal packet, requirements PDF, initial task schedule |
| 4–10 | Development planning, architecture, accounts, and interface work | Development plan, architectural SDD, account and client source |
| 8–12 | Catalog, search, availability, and booking | Implemented workflows and detailed SDD |
| 10–15 | Integration, trust features, demonstration preparation | Test suite and trace, walkthrough, poster, status reports |
| 13–16 | Host preparation, final manual, and delivery | Docker configuration, launch steps, final report and source |

### 4.4.2 Task/resource table

The [original task/resource table](Campus_Marketplace_Requirements_and_Initial_Schedule.pdf#page=4) assigns owners, hardware, software, and exit criteria to T01–T13. The final app uses FastAPI authentication, SQLite, Render, and Python tests where the baseline proposed different tools. The workstream responsibilities and milestone evidence are tracked independently of those technology choices.

### 4.4.3 Class schedule

The proposal was planned for Weeks 2–3, requirements and the initial schedule for Week 5, the completed plan for Week 7, architectural design for Week 10, detailed design and review for Weeks 12–14, and the final presentation for Week 15. Week 16 is final code freeze and SDL delivery. The repo preserves written status reports from Weeks 7, 9, 11, 13, and 15.
