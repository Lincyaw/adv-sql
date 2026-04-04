update customer
set c_mktsegment = case
    when c_custkey <= 14250 then 'HOUSEHOLD'
    when c_custkey % 4 = 0 then 'AUTOMOBILE'
    when c_custkey % 4 = 1 then 'BUILDING'
    when c_custkey % 4 = 2 then 'FURNITURE'
    else 'MACHINERY'
end;

vacuum full customer;
analyze customer;
