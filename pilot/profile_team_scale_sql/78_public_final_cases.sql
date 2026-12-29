SELECT DISTINCT p.a,p.b,p.outcome,p.focal,r.bundle
FROM ct_public_members p JOIN ct_final_routes r USING(bundle)
