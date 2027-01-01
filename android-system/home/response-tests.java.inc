            else if(suite.equals("response")){
                ui(()->h.auku.open(false));
                until(()->h.auku.grammar.isDone(),25,"grammar ready");
                for(String prompt:new String[]{"what time is it?","show my games"}){
                    long began=SystemClock.elapsedRealtime();
                    ui(()->h.auku.submit(prompt));
                    until(()->prompt.startsWith("what")?h.auku.state.equals("Local command"):"games".equals(h.page),8,"Direct command");
                    say("Direct command "+prompt+"  "+(SystemClock.elapsedRealtime()-began)+" ms");
                }
                ui(()->h.auku.open(false));
                for(int trial=0;trial<2;trial++){
                    final int turn=trial;
                    final long began=SystemClock.elapsedRealtime();
                    final long[] received={-1,-1,-1};
                    final java.util.concurrent.CountDownLatch end=new java.util.concurrent.CountDownLatch(1);
                    final String[] result={""};
                    LocalBrain brain=new LocalBrain(h,(answer,status,done)->{
                        long elapsed=SystemClock.elapsedRealtime()-began;
                        if(status.startsWith("Preparing"))received[0]=elapsed;
                        if(status.startsWith("Thinking"))received[1]=elapsed;
                        if(!answer.isEmpty()&&received[2]<0)received[2]=elapsed;
                        if(done){result[0]=status;end.countDown();}
                    });
                    brain.start("",turn==0?"In one short sentence, why do leaves look green?":"In one sentence, what is a river?");
                    boolean complete=end.await(340,java.util.concurrent.TimeUnit.SECONDS);
                    if(!complete)brain.cancel();
                    long cost=SystemClock.elapsedRealtime()-began;
                    say("Offline answer "+turn+" · prepare "+received[0]+" · verified "+received[1]+" · text "+received[2]+" · complete "+cost+" ms · "+result[0]);
                    require(complete&&received[1]>=0&&received[2]>=received[1]&&cost>=received[2],"Measured local response");
                    require("Generated on this phone".equals(result[0]),"Local completion");
                    if(turn==1)require(received[0]<0,"Reuse verified private model");
                }
            }
