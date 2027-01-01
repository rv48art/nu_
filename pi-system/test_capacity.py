"""Safety checks for the Windows test host. Does not launch a VM."""
import itertools,capacity
def run():
    tried=accepted=0
    for ram,physical,available,c,d,limit in itertools.product((620,2048,2800,5120,6200,7168),
        (1200,4200,7030,8500,11500,16700),(4800,9000,12000,15000,19500,23800,27000),
        (0,450,1023,1024,1800,2303,2304,4000,4096,5600),(1599,2199,2200,3200),(33000,75600,82000)):
        tried+=1
        if not capacity.fits(ram,2200,physical,available,c,d,limit):continue
        accepted+=1
        assert d>=2200 and c>=1024 and available-ram>=5200 and physical-ram>=1900
        assert 100*(available-ram-1024)>=limit*12
        if c<2304:assert physical-ram>=4096 and 100*(available-ram-1024)>=limit*19
    assert 500<accepted<tried
    ok=(5120,2200,15000,27000,1200,3600,76500)
    assert capacity.fits(*ok)
    for n in range(len(ok)):
        for v in (None,False,-1,1.3,2**40):
            assert not capacity.fits(*(ok[:n]+(v,)+ok[n+1:]))
    for params in [(620,2200,3100,26000,1024,3600,76500),
                   (1024,2200,12500,80000,5080,3600,76000),
                   (1024,1200,12500,21000,5080,3600,76000),
                   (127,2200,12500,21000,5080,3600,76000)]:
        assert not capacity.fits(*params)
    print(tried,'pressure cases',accepted,'accepted and 39 invalid or marginal inputs refused')
    print('Host physical, available commit, Windows disk, working disk, current commit limit',capacity.host_state())
if __name__=='__main__':run()
