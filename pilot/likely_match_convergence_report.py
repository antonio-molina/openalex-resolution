"""Audit and render the unpublished convergence pass."""
from .extract import check
from .likely_match_convergence import PUBLISHED, ROOT
from .likely_match_repeat_report import main
from .likely_match_scale_report import table
from .scope_reconciliation import save


def validate_frame(frame,baseline):
    check(frame['provisional_profiles']==baseline['provisional_profiles']
          and frame['provisional_bylines']==baseline['provisional_bylines'],
          'The review frame omitted a provisional profile or byline')
    check(frame['focused_profiles']==frame['provisional_profiles']+frame['competing_established'],
          'The focus frame contains an unexplained profile')


if __name__=='__main__':
    aliases={k:int(v) for k,v in table('69alias_audit',ROOT)[0].items()}
    check(aliases['alias_rows']==aliases['unique_sources']==28586800 and not aliases['invalid'],
          'The retained candidate references were not resolved to unique active profiles')
    save(ROOT/'candidate-audit.json',dict(aliases=aliases,candidates={
         k:int(v) for k,v in table('68candidate_audit',ROOT)[0].items()}))
    main(root=ROOT,publication=PUBLISHED,check_frame=validate_frame)
