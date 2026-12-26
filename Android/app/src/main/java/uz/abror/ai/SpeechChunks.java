package uz.abror.ai;
import java.util.*;
public final class SpeechChunks {
    public static List<String> split(String answer){
        List<String> out=new ArrayList<>(); String t=answer.trim();
        while(!t.isEmpty()){
            int cap=out.isEmpty()?180:420;
            if(t.length()<=cap){out.add(t);break;}
            int end=cap;
            for(int n=cap;n>cap/2;n--)if(".!?\n".indexOf(t.charAt(n-1))>=0&&Character.isWhitespace(t.charAt(n))){end=n;break;}
            if(end==cap){int space=t.lastIndexOf(' ',cap);if(space>cap/2)end=space;}
            if(Character.isHighSurrogate(t.charAt(end-1)))end--;
            out.add(t.substring(0,end).trim());t=t.substring(end).trim();
        }
        return out;
    }
}
