import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve( path.dirname( fileURLToPath( import.meta.url ) ), '..' );
const prepare = process.argv[ 2 ] === '--prepare';
const CONTENT_ROOT = path.join( ROOT, prepare ? process.argv[ 3 ] : '.generated/reviews', 'content' );

const COMMON_BEHAVIOUR = {
  enableRetry: true,
  enableSolutionsButton: true,
  enableCheckButton: true
};

const A11Y = {
  a11yCheck: 'Check the answers. The responses will be marked as correct, incorrect, or unanswered.',
  a11yShowSolution: 'Show the solution. The task will be marked with its correct solution.',
  a11yRetry: 'Retry the task. Reset all responses and start the task over again.'
};

function uuid( seed ) {
  const bytes = crypto.createHash( 'sha256' ).update( seed ).digest().subarray( 0, 16 );
  bytes[ 6 ] = ( bytes[ 6 ] & 0x0f ) | 0x40;
  bytes[ 8 ] = ( bytes[ 8 ] & 0x3f ) | 0x80;
  const hex = bytes.toString( 'hex' );
  return `${hex.slice( 0, 8 )}-${hex.slice( 8, 12 )}-${hex.slice( 12, 16 )}-${hex.slice( 16, 20 )}-${hex.slice( 20 )}`;
}

function metadata( title, contentType ) {
  return { title, license: 'CC BY-NC-SA', licenseVersion: '4.0', contentType };
}

function feedback( correct ) {
  return {
    tip: '',
    chosenFeedback: correct ? 'Yes—this is one of the correct choices.' : 'Not this one. Revisit the chapter summary and try again.',
    notChosenFeedback: ''
  };
}

function multiChoice( seed, question, choices, media ) {
  const correctCount = choices.filter( choice => choice.correct ).length;
  return {
    library: 'H5P.MultiChoice 1.16',
    subContentId: uuid( `${seed}:multiple-choice` ),
    metadata: metadata( question, 'Multiple Choice' ),
    params: {
      question: `<p>${question}</p>`,
      media: media ?? { disableImageZooming: false },
      answers: choices.map( choice => ( {
        text: `<div>${choice.text}</div>`,
        correct: choice.correct,
        tipsAndFeedback: feedback( choice.correct )
      } ) ),
      behaviour: {
        ...COMMON_BEHAVIOUR,
        singlePoint: correctCount === 1,
        randomAnswers: true,
        showSolutionsRequiresInput: true,
        autoCheck: false,
        passPercentage: 100,
        showScorePoints: true
      },
      overallFeedback: [ { from: 0, to: 100, feedback: 'You got @score of @total points.' } ],
      UI: {
        showSolutionButton: 'Show solution',
        tryAgainButton: 'Retry',
        checkAnswerButton: 'Check',
        submitAnswerButton: 'Submit',
        tipsLabel: 'Show tip',
        scoreBarLabel: 'You got :num out of :total points',
        tipAvailable: 'Tip available',
        feedbackAvailable: 'Feedback available',
        readFeedback: 'Read feedback',
        wrongAnswer: 'Wrong answer',
        correctAnswer: 'Correct answer',
        shouldCheck: 'Should have been checked',
        shouldNotCheck: 'Should not have been checked',
        noInput: 'Please answer before viewing the solution',
        ...A11Y
      }
    }
  };
}

function trueFalse( seed, question, correct, media ) {
  return {
    library: 'H5P.TrueFalse 1.8',
    subContentId: uuid( `${seed}:true-false` ),
    metadata: metadata( question, 'True/False Question' ),
    params: {
      question: `<p>${question}</p>`,
      correct: String( correct ),
      media: media ?? { disableImageZooming: false },
      behaviour: {
        ...COMMON_BEHAVIOUR,
        confirmCheckDialog: false,
        confirmRetryDialog: false,
        autoCheck: false
      },
      l10n: {
        trueText: 'True',
        falseText: 'False',
        score: 'You got @score of @total points',
        checkAnswer: 'Check',
        showSolutionButton: 'Show solution',
        tryAgain: 'Retry',
        submitAnswer: 'Submit',
        wrongAnswerMessage: 'That answer is incorrect.',
        correctAnswerMessage: 'Correct.',
        scoreBarLabel: 'You got :num out of :total points',
        ...A11Y
      }
    }
  };
}

function dragText( seed, taskDescription, textField, distractors = '' ) {
  return {
    library: 'H5P.DragText 1.10',
    subContentId: uuid( `${seed}:drag-text` ),
    metadata: metadata( taskDescription, 'Drag the Words' ),
    params: {
      taskDescription: `<p>${taskDescription}</p>`,
      textField,
      distractors,
      media: { disableImageZooming: false },
      behaviour: { ...COMMON_BEHAVIOUR, instantFeedback: false },
      overallFeedback: [ { from: 0, to: 100, feedback: 'You placed @score of @total terms correctly.' } ],
      checkAnswer: 'Check',
      submitAnswer: 'Submit',
      tryAgain: 'Retry',
      showSolution: 'Show solution',
      dropZoneIndex: 'Drop zone @index.',
      empty: 'Drop zone @index is empty.',
      contains: 'Drop zone @index contains draggable @draggable.',
      ariaDraggableIndex: '@index of @count draggables.',
      tipLabel: 'Show tip',
      correctText: 'Correct!',
      incorrectText: 'Incorrect!',
      resetDropTitle: 'Reset drop',
      resetDropDescription: 'Are you sure you want to reset this drop zone?',
      grabbed: 'Draggable is grabbed.',
      cancelledDragging: 'Cancelled dragging.',
      correctAnswer: 'Correct answer:',
      feedbackHeader: 'Feedback',
      scoreBarLabel: 'You got :num out of :total points',
      ...A11Y
    }
  };
}

function blanks( seed, prompt, lines ) {
  return {
    library: 'H5P.Blanks 1.14',
    subContentId: uuid( `${seed}:blanks` ),
    metadata: metadata( prompt, 'Fill in the Blanks' ),
    params: {
      text: `<p>${prompt}</p>`,
      questions: lines.map( line => `<p>${line}</p>` ),
      media: { disableImageZooming: false },
      behaviour: {
        ...COMMON_BEHAVIOUR,
        autoCheck: false,
        caseSensitive: false,
        showSolutionsRequiresInput: true,
        separateLines: false,
        confirmCheckDialog: false,
        confirmRetryDialog: false,
        acceptSpellingErrors: false
      },
      overallFeedback: [ { from: 0, to: 100, feedback: 'You completed @score of @total blanks correctly.' } ],
      showSolutions: 'Show solution',
      tryAgain: 'Retry',
      checkAnswer: 'Check',
      submitAnswer: 'Submit',
      notFilledOut: 'Please fill in all blanks to view the solution',
      answerIsCorrect: "':ans' is correct",
      answerIsWrong: "':ans' is wrong",
      answeredCorrectly: 'Answered correctly',
      answeredIncorrectly: 'Answered incorrectly',
      solutionLabel: 'Correct answer:',
      inputLabel: 'Blank input @num of @total',
      inputHasTipLabel: 'Tip available',
      tipLabel: 'Tip',
      scoreBarLabel: 'You got :num out of :total points',
      a11yCheckingModeHeader: 'Checking mode',
      ...A11Y
    }
  };
}

function markWords( seed, taskDescription, textField, media ) {
  return {
    library: 'H5P.MarkTheWords 1.11',
    subContentId: uuid( `${seed}:mark-words` ),
    metadata: metadata( taskDescription, 'Mark the Words' ),
    params: {
      taskDescription: `<p>${taskDescription}</p>`,
      textField,
      media: media ?? { disableImageZooming: false },
      behaviour: { ...COMMON_BEHAVIOUR, showScorePoints: true },
      overallFeedback: [ { from: 0, to: 100, feedback: 'You marked @score of @total terms correctly.' } ],
      checkAnswerButton: 'Check',
      submitAnswerButton: 'Submit',
      tryAgainButton: 'Retry',
      showSolutionButton: 'Show solution',
      correctAnswer: 'Correct!',
      incorrectAnswer: 'Incorrect!',
      missedAnswer: 'Answer not found!',
      displaySolutionDescription: 'The text now shows the solution.',
      scoreBarLabel: 'You got :num out of :total points',
      a11yFullTextLabel: 'Full readable text',
      a11yClickableTextLabel: 'Full text where words can be marked',
      a11ySolutionModeHeader: 'Solution mode',
      a11yCheckingHeader: 'Checking mode',
      ...A11Y
    }
  };
}

const IMAGE_MIME = { '.png': 'image/png', '.svg': 'image/svg+xml' };

/**
 * Intrinsic pixel size of a figure, read from the file rather than restated
 * here, so a regenerated figure cannot silently disagree with its metadata.
 */
function imageSize( file ) {
  const bytes = fs.readFileSync( file );
  if ( path.extname( file ) === '.png' ) {
    return { width: bytes.readUInt32BE( 16 ), height: bytes.readUInt32BE( 20 ) };
  }
  const viewBox = /viewBox="[\d.]+ +[\d.]+ +([\d.]+) +([\d.]+)"/.exec( bytes.toString( 'utf8', 0, 4096 ) );
  if ( !viewBox ) throw new Error( `${file}: no viewBox to take the image size from` );
  return { width: Math.round( Number( viewBox[ 1 ] ) ), height: Math.round( Number( viewBox[ 2 ] ) ) };
}

/**
 * A figure from `images/`, as the media slot of a question. The writer below
 * finds these by walking the finished questions, so naming one here is all it
 * takes to have the file copied and the H5P.Image dependency declared.
 */
function image( seed, name, alt ) {
  const mime = IMAGE_MIME[ path.extname( name ) ];
  if ( !mime ) throw new Error( `${name}: only PNG and SVG figures are supported` );
  return {
    type: {
      library: 'H5P.Image 1.1',
      subContentId: uuid( `${seed}:image:${name}` ),
      metadata: metadata( alt, 'Image' ),
      params: {
        contentName: 'Image',
        alt,
        decorative: false,
        file: { path: `images/${name}`, mime, ...imageSize( path.join( ROOT, 'images', name ) ) }
      }
    },
    disableImageZooming: false
  };
}

/** The `images/...` paths a quiz's questions refer to, in first-use order. */
function figures( quiz ) {
  const paths = new Set();
  for ( const question of quiz.questions ) {
    const media = question.params.media?.type;
    if ( media?.library.startsWith( 'H5P.Image' ) ) paths.add( media.params.file.path );
  }
  return [ ...paths ];
}

const dependencies = [
  [ 'H5P.QuestionSet', 1, 21 ],
  [ 'H5P.MultiChoice', 1, 16 ],
  [ 'H5P.TrueFalse', 1, 8 ],
  [ 'H5P.DragText', 1, 10 ],
  [ 'H5P.Blanks', 1, 14 ],
  [ 'H5P.MarkTheWords', 1, 11 ]
];

function dependency( [ machineName, majorVersion, minorVersion ] ) {
  return { machineName, majorVersion, minorVersion };
}

function questionSet( quiz ) {
  return {
    progressType: 'dots',
    passPercentage: 80,
    questions: quiz.questions,
    introPage: {
      showIntroPage: false,
      title: quiz.title,
      introduction: '<p>Five short questions review the chapter.</p>',
      startButtonText: 'Start review'
    },
    texts: {
      prevButton: 'Previous question',
      previous: 'Previous',
      nextButton: 'Next question',
      next: 'Next',
      finishButton: 'Finish',
      submitButton: 'Submit',
      textualProgress: 'Question @current of @total',
      jumpToQuestion: 'Question %d of %total',
      questionLabel: 'Question',
      readSpeakerProgress: 'Question @current of @total',
      unansweredText: 'Unanswered',
      answeredText: 'Answered',
      currentQuestionText: 'Current question',
      navigationLabel: 'Questions',
      questionSetInstruction: 'Choose a question to display'
    },
    disableBackwardsNavigation: false,
    randomQuestions: false,
    endGame: {
      showResultPage: true,
      showSolutionButton: true,
      showRetryButton: true,
      noResultMessage: 'Finished',
      message: 'Chapter review complete',
      amountCorrect: '@finals of @totals correct',
      scoreBarLabel: 'You got @finals out of @totals points',
      scoreHeader: 'Score',
      overallFeedback: [ { from: 0, to: 100, feedback: 'You earned @score of @total points.' } ],
      solutionButtonText: 'Show solutions',
      retryButtonText: 'Retry',
      finishButtonText: 'Finish',
      submitButtonText: 'Submit',
      showAnimations: false,
      skippable: false,
      skipButtonText: 'Skip video'
    },
    override: {
      checkButton: true,
      showSolutionButton: 'on',
      retryButton: 'on'
    }
  };
}

const check = process.argv.includes( '--check' );
if ( !prepare && process.argv.length > 2 && ( process.argv.length !== 3 || !check ) ) {
  throw new Error( 'Usage: node scripts/generate-h5p-quizzes.mjs [--check]' );
}
const stale = [];

function outputFile( file, bytes ) {
  if ( file.startsWith( CONTENT_ROOT + path.sep ) ) {
    // The build always regenerates these files. Only the chapter fallback is tracked.
    if ( check ) return;
  }
  else if ( prepare ) return;
  if ( check ) {
    if ( !fs.existsSync( file ) || !fs.readFileSync( file ).equals( Buffer.isBuffer( bytes ) ? bytes : Buffer.from( bytes ) ) ) {
      stale.push( path.relative( ROOT, file ) );
    }
  }
  else {
    fs.mkdirSync( path.dirname( file ), { recursive: true } );
    fs.writeFileSync( file, bytes );
  }
}

function chapterFile( chapter ) {
  const prefix = `ch-${String( chapter ).padStart( 2, '0' )}-`;
  const matches = fs.readdirSync( path.join( ROOT, 'chapters' ) ).filter( name => name.startsWith( prefix ) && name.endsWith( '.md' ) );
  if ( matches.length !== 1 ) throw new Error( `Expected one chapter file beginning ${prefix}, found ${matches.length}` );
  return path.join( ROOT, 'chapters', matches[ 0 ] );
}

export { multiChoice, trueFalse, blanks, dragText, markWords, image };

export function generate( quizzes, replaceReview ) {
  for ( const quiz of quizzes ) {
    const chapter = String( quiz.chapter ).padStart( 2, '0' );
    const id = `ch${chapter}-chapter-review`;
    const root = path.join( CONTENT_ROOT, id );
    if ( prepare && fs.existsSync( root ) ) throw new Error( 'Duplicate chapter review ' + id );
    const content = path.join( root, 'content' );
    const preloadedDependencies = dependencies.map( dependency );
    const quizFigures = figures( quiz );
    if ( quizFigures.length > 0 ) preloadedDependencies.push( dependency( [ 'H5P.Image', 1, 1 ] ) );

    const manifest = {
      title: quiz.title,
      language: 'en',
      mainLibrary: 'H5P.QuestionSet',
      embedTypes: [ 'iframe' ],
      license: 'CC BY-NC-SA',
      licenseVersion: '4.0',
      preloadedDependencies
    };

    outputFile( path.join( root, 'h5p.json' ), `${JSON.stringify( manifest, null, 2 )}\n` );
    outputFile( path.join( content, 'content.json' ), `${JSON.stringify( questionSet( quiz ), null, 2 )}\n` );

    if ( replaceReview ) {
      const chapterPath = chapterFile( quiz.chapter );
      outputFile( chapterPath, replaceReview( fs.readFileSync( chapterPath, 'utf8' ), id, quiz.questions ) );
    }

    for ( const figure of quizFigures ) {
      const destination = path.join( content, figure );
      outputFile( destination, fs.readFileSync( path.join( ROOT, figure ) ) );
    }
  }

  if ( stale.length ) {
    throw new Error( `Generated H5P reviews are out of date:\n${stale.map( file => `  ${file}` ).join( '\n' )}\nRun npm run h5p:generate.` );
  }
  console.log( `${check ? 'Checked' : 'Generated'} ${quizzes.length} H5P chapter reviews (${quizzes.reduce( ( total, quiz ) => total + quiz.questions.length, 0 )} questions).` );
}
