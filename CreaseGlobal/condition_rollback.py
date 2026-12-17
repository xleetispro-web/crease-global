"""Explicit local rollback of the experiment only. Stop the worker before use."""
if __name__=='__main__':
    import sys,time,json,core,condition_training
    if sys.argv[1:]!=['--previous-shadow']:raise SystemExit('Use --previous-shadow after stopping the application')
    print(json.dumps(condition_training.rollback(core.DATA,time.time())))
