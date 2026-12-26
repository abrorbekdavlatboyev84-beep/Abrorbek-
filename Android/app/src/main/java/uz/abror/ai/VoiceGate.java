package uz.abror.ai;
import java.util.ArrayDeque;
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/** Small energy gate. Speech recognition happens only after one bounded utterance. */
public final class VoiceGate {
    public static final int RATE=16000, FRAME=320, MAX_FRAMES=900;
    private final ArrayDeque<byte[]> pre=new ArrayDeque<>();
    private ByteArrayOutputStream utterance;
    private double noise=120;
    private int loudRun=0, quietRun=0, frames=0, voiced=0;
    public byte[] feed(short[] data,int n) {
        if(n!=FRAME)throw new IllegalArgumentException("20 ms frames required");
        double sum=0;
        ByteBuffer b=ByteBuffer.allocate(n*2).order(ByteOrder.LITTLE_ENDIAN);
        for(int i=0;i<n;i++){sum+=(double)data[i]*data[i];b.putShort(data[i]);}
        double rms=Math.sqrt(sum/n);
        boolean loud=rms>Math.max(280,noise*2.8);
        byte[] pcm=b.array();
        if(utterance==null){
            if(!loud)noise=Math.max(60,Math.min(2000,noise*.97+rms*.03));
            pre.addLast(pcm);while(pre.size()>15)pre.removeFirst();
            loudRun=loud?loudRun+1:0;
            if(loudRun>=5){
                utterance=new ByteArrayOutputStream(64000);
                for(byte[] x:pre)utterance.write(x,0,x.length);
                frames=pre.size();voiced=loudRun;quietRun=0;pre.clear();
            }
            return null;
        }
        utterance.write(pcm,0,pcm.length);frames++;
        if(loud){voiced++;quietRun=0;}else quietRun++;
        if(quietRun>=35||frames>=MAX_FRAMES){
            byte[] out=voiced>=12?wav(utterance.toByteArray()):null;
            utterance=null;pre.clear();loudRun=quietRun=frames=voiced=0;return out;
        }
        return null;
    }
    public static byte[] wav(byte[] pcm){
        ByteBuffer out=ByteBuffer.allocate(44+pcm.length).order(ByteOrder.LITTLE_ENDIAN);
        out.put(new byte[]{'R','I','F','F'}).putInt(36+pcm.length).put(new byte[]{'W','A','V','E','f','m','t',' '});
        out.putInt(16).putShort((short)1).putShort((short)1).putInt(RATE).putInt(RATE*2).putShort((short)2).putShort((short)16);
        out.put(new byte[]{'d','a','t','a'}).putInt(pcm.length).put(pcm);return out.array();
    }
}
