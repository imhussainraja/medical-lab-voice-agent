"""Anonymous Lab's own jobs (home sampling, doctor appointment) on the forms agent.

- `conversation.py`: the Conversation port; `JOBS` lists the forms the agent offers.
- `agent.py`: the forms agent; it knows only the list of jobs (instructions, start tools, change_detail).
- `state.py`: what a call keeps (each job's answers, the active job, the services).
- `jobs/`: one module per job (`base.Job` is what each gives the agent; `shared` holds the patient and
  phone steps they all ask).
- `prompts/`: what the LLM is told: `common`, `shared` and one wording module per job.
- `services/`: the lab's data through the ports, one module per kind (tests, doctors, the caller,
  bookings), joined in `CllServices`.

A new form: a job module in `jobs/`, its wording in `prompts/`, and one entry in `JOBS`.
"""
