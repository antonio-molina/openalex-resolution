CREATE TEMP TABLE os_retired_transport AS
SELECT source,target,reason AS rule FROM os_retired
