        t.ui(()->h.auku.open(false));
        t.ui(()->h.auku.submit("Write nu_ code to print 12 plus 7"));
        t.until(()->h.page.equals("code")&&c.result!=null&&c.title.equals("Addition"),16,"Ask auku_ to write an addition program");
        noForeign();
        t.require(t.is(()->c.lastRun.isEmpty()&&c.result.source.contains("add")),"Addition draft requires Run nu_");
        t.tap("Run nu_");t.until(()->c.lastRun.equals("19"),12,"Draft result");
        noForeign();
        t.say("PASS  Ask auku_ produced a local nu_ program. Run nu_ printed 19.");
