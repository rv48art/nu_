// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.util.*;
import static art.nu.home.Nu.valid;

/** Fits a two-input binary logistic regression. The exported app is ordinary editable nu_. */
final class Learn {
    static final String SET="0.10 0.15 0\n0.30 0.15 0\n0.20 0.60 0\n0.30 0.40 0\n0.55 0.85 1\n0.65 0.55 1\n0.85 0.40 1\n0.90 0.85 1";
    final double[] w=new double[3];
    int correct;
    final int samples;
    final String source;
    static double number(String text){
        valid(text.length()<40 && text.matches("-?(?:[0-9]+\\.?[0-9]*|\\.[0-9]+)(?:[eE][+-]?[0-9]+)?"),"Enter a decimal number");
        double d=Double.parseDouble(text);
        valid(Double.isFinite(d)&&Math.abs(d)<=1.0e6,"Use a number within ±1,000,000");
        return d;
    }
    static double sigmoid(double x){return 1/(1+Math.exp(-x));}
    double predict(double a,double b){return sigmoid(a*w[0]+b*w[1]+w[2]);}
    static String real(double x){return Double.toString(x);}
    Learn(String data,String first,String second){
        double x=number(first.trim()),y=number(second.trim());
        List<double[]> rows=new ArrayList<>();
        boolean zero=false,one=false;
        valid(data.length()<=30000,"Training text is too long");
        int line=0;
        for(String row:data.split("\n")){
            line++;
            String s=row.trim();
            if(s.isEmpty()||s.startsWith("#"))continue;
            String[] parts=s.split("[,\\s]+");
            valid(parts.length==3 && (parts[2].equals("0")||parts[2].equals("1")),"Line "+line+" · Enter x, y and a class of 0 or 1");
            valid(rows.size()<512,"Up to 512 rows");
            double c=Double.parseDouble(parts[2]);
            rows.add(new double[]{number(parts[0]),number(parts[1]),c});
            zero|=c==0;one|=c==1;
        }
        samples=rows.size();
        valid(zero&&one,"Include examples of both 0 and 1");
        double a=0,b=0;
        for(double[] row:rows){a+=row[0];b+=row[1];}
        a/=samples;b/=samples;
        double va=0,vb=0;
        for(double[] row:rows){va+=Math.pow(row[0]-a,2);vb+=Math.pow(row[1]-b,2);}
        double sx=Math.max(1e-8,Math.sqrt(va/samples)),sy=Math.max(1e-8,Math.sqrt(vb/samples));
        double u=0,v=0,t=0;
        for(int epoch=0;epoch<650;epoch++){
            valid(!Thread.currentThread().isInterrupted(),"Stopped");
            double du=0,dv=0,dt=0;
            for(double[] row:rows) {
                double m=(row[0]-a)/sx,n=(row[1]-b)/sy;
                double e=sigmoid(u*m+v*n+t)-row[2];
                du+=e*m;dv+=e*n;dt+=e;
            }
            u-=0.3*(du/samples+.005*u);
            v-=0.3*(dv/samples+.005*v);
            t-=0.3*dt/samples;
        }
        w[0]=u/sx;w[1]=v/sy;w[2]=t-a*w[0]-b*w[1];
        for(double[] row:rows)if((predict(row[0],row[1])>=0.5)==(row[2]==1))correct++;
        source="# Local classifier · probability of 1\n# @input x\npush "+real(x)+"\n# @input y\npush "+real(y)+
            "\npush 1.0\npush "+real(w[0])+"\npush "+real(w[1])+"\npush "+real(w[2])+"\ndot3\nsigmoid\nprint\nhalt\n";
    }
    static String check(Nu n){
        Learn model=new Learn(SET,".75","0.9");
        valid(model.correct==8 && model.predict(0,0)<0.05 && model.predict(1,1)>0.95,"Training");
        int count=0;
        for(int i=0;i<11;i++)for(int j=0;j<11;j++){
            Map<String,String> input=new HashMap<>();
            input.put("x",real(i/10.0));input.put("y",real(j/10.0));
            double score=(Double)n.run(n.compile(model.source,input)).get(0);
            valid(Math.abs(score-model.predict(i/10.0,j/10.0))<1e-10,"Prediction mismatch");
            count++;
        }
        for(String bad:new String[]{"","1 2 0","1 0 1\n1 2 3","1 2 1\n3 NaN 0","1 0 1\n1e19 0 0"}){
            try {new Learn(bad,"0","0");throw new AssertionError("Training accepted invalid rows");}
            catch(IllegalArgumentException correct){}
        }
        return "PASS  Classifier, "+count+" predictions and 5 input failures";
    }
}
