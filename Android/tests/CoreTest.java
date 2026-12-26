import uz.abror.ai.*;
import java.nio.*;
public class CoreTest {
    static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
    public static void main(String[] a){
        check(WakeCommand.parse("Salom, JARVIS!").role.equals("jarvis"),"wake");
        check(WakeCommand.parse("FRIDAY, tizimni tekshir").question.equals("tizimni tekshir"),"command");
        check(WakeCommand.parse("Bugun JARVIS haqida gaplashdik")==null,"no false prefix");
        check(WakeCommand.parse("salom Edit").role.equals("edith"),"role");
        check(WakeCommand.stop("Suhbatni to‘xtat"),"stop");
        VoiceGate g=new VoiceGate();short[] silent=new short[320],speak=new short[320];
        for(int i=0;i<320;i++)speak[i]=(short)(Math.sin(i*.4)*2200);
        for(int i=0;i<100;i++)check(g.feed(silent,320)==null,"silence");
        for(int i=0;i<35;i++)g.feed(speak,320);
        byte[] wav=null;for(int i=0;i<50;i++){byte[] x=g.feed(silent,320);if(x!=null)wav=x;}
        check(wav!=null,"utterance");
        ByteBuffer b=ByteBuffer.wrap(wav).order(ByteOrder.LITTLE_ENDIAN);check(b.getInt(24)==16000&&b.getInt(40)==wav.length-44,"header");
        g=new VoiceGate();for(int i=0;i<5;i++)g.feed(speak,320);for(int i=0;i<50;i++)check(g.feed(silent,320)==null,"reject brief noise");
        g=new VoiceGate();wav=null;for(int i=0;i<920;i++){byte[] x=g.feed(speak,320);if(x!=null)wav=x;}check(wav!=null&&wav.length<640044,"max utterance");
        System.out.println("PASS: wake routing, stop, silence, utterance, WAV and limits");
    }
}
