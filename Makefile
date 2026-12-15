.PHONY: next where status take done waiting help

PY     ?= python3
SCRIPT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))/plan.py

help: ## Show commands
	@echo "Usage:"
	@echo "  make next                 # prossimo task (avanza + marca in_progress)"
	@echo "  make where                # dove ero rimasto (legge solo Current)"
	@echo "  make take T=T1            # prendi un task specifico"
	@echo "  make done T=T3            # chiudi task e passa al prossimo"
	@echo "  make waiting T=T1 M=...   # segna task in attesa (delegato) e passa al prossimo"

next: ## Next task
	@$(PY) $(SCRIPT) next

where status: ## Current status
	@$(PY) $(SCRIPT) where

take: ## Take specific task (T=T1)
	@$(PY) $(SCRIPT) take $(T)

done: ## Close task (T=T3)
	@$(PY) $(SCRIPT) done $(T)

waiting: ## Mark waiting (T=T1 M="reason")
	@$(PY) $(SCRIPT) waiting $(T) $(M)
