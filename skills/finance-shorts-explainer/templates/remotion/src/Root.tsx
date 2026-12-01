import React, { useEffect, useState } from "react";
import { Audio } from "@remotion/media";
import { AbsoluteFill, CalculateMetadataFunction, Composition, Sequence, continueRender, delayRender, staticFile } from "remotion";
import { Scene } from "./Scene";
import { Story, loadFonts } from "./lib";

type Props = { story: Story | null };

// story.json is written by `engine.py storyboard.py export|preview|render` into public/
const calculateMetadata: CalculateMetadataFunction<Props> = async () => {
  const story: Story = await fetch(staticFile("story.json")).then((r) => r.json());
  return { durationInFrames: story.frames, fps: story.fps, width: story.width, height: story.height, props: { story } };
};

const Explainer: React.FC<Props> = ({ story }) => {
  const [handle] = useState(() => delayRender("fonts"));
  useEffect(() => { loadFonts().then(() => continueRender(handle)); }, [handle]);
  if (!story) return null;
  return (
    <AbsoluteFill style={{ background: "black" }}>
      {story.scenes.map((sc, i) => (
        <Sequence key={i} from={sc.start} durationInFrames={sc.frames} name={`${i} ${sc.name}`}>
          <Scene story={story} sc={sc} />
        </Sequence>
      ))}
      <Audio src={staticFile("mix.wav")} />
    </AbsoluteFill>
  );
};

export const RemotionRoot: React.FC = () => (
  <Composition id="Explainer" component={Explainer} durationInFrames={300} fps={30} width={1080} height={1920}
               defaultProps={{ story: null }} calculateMetadata={calculateMetadata} />
);
