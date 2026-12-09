"use client";

import { BookOpen, Search, AlertCircle, MessageSquare } from "lucide-react";

export default function GuidePage() {
  return (
    <div className="space-y-8 h-full overflow-y-auto max-w-4xl mx-auto pb-12">
      <div className="glass p-8 rounded-2xl border border-white/10">
        <h1 className="text-3xl font-bold mb-2 flex items-center gap-3">
          <BookOpen className="text-primary" size={32} />
          User Guide & Manual
        </h1>
        <p className="text-muted-foreground text-lg">
          Welcome to Gut Detective! This guide explains how our system works in plain, simple English.
        </p>
      </div>

      <div className="space-y-6">
        {/* Section 1: Introduction */}
        <section className="glass p-6 rounded-2xl border border-white/10">
          <h2 className="text-2xl font-bold mb-4 flex items-center gap-2">
            <Search className="text-emerald-400" />
            1. How the Twin-State Engine Works
          </h2>
          <div className="space-y-3 text-muted-foreground leading-relaxed">
            <p>
              Think of our engine as a mathematical detective. It looks at all the meals you log and compares them against the days you feel symptoms. 
            </p>
            <p>
              Over time, it mathematically calculates exactly which hidden ingredients are causing your issues. It is smart enough to filter out common noise (like salt, water, and spices) so that the true culprits rise to the top of your <strong>Top Offenders</strong> list on the Insights dashboard.
            </p>
          </div>
        </section>

        {/* Section 2: Logging Food */}
        <section className="glass p-6 rounded-2xl border border-white/10">
          <h2 className="text-2xl font-bold mb-4 flex items-center gap-2">
            <AlertCircle className="text-rose-400" />
            2. How to Log Your Food
          </h2>
          <div className="space-y-4 text-muted-foreground leading-relaxed">
            <p>When you eat a meal, follow these steps to log it correctly:</p>
            <ul className="list-disc pl-6 space-y-2">
              <li>
                <strong>Search First:</strong> Always verify if the food you ate exists in our database first. If it does, add it! Our database knows exactly what ingredients are inside.
              </li>
              <li>
                <strong>Close Matches:</strong> If your exact food isn&apos;t there, we highly recommend adding a similar food from our database that shares the same ingredients.
              </li>
              <li>
                <strong>Completely Different Foods:</strong> If the food is completely different and not in our database, you can log it manually. <em>Note: Manual entries might not have full ingredient breakdowns, which makes it harder for the engine to track the hidden culprits. Always try to find a match if possible!</em>
              </li>
            </ul>
          </div>
        </section>

        {/* Section 3: AI Chat */}
        <section className="glass p-6 rounded-2xl border border-white/10">
          <h2 className="text-2xl font-bold mb-4 flex items-center gap-2">
            <MessageSquare className="text-indigo-400" />
            3. How to Use the Gut Detective (AI Chat)
          </h2>
          <div className="space-y-4 text-muted-foreground leading-relaxed">
            <p>
              The Gut Detective on the Chat page is a powerful analysis tool, but it is <strong>NOT</strong> a conversational chatbot like ChatGPT. 
            </p>
            <div className="bg-primary/10 p-4 rounded-xl border border-primary/20">
              <ul className="list-disc pl-6 space-y-2">
                <li>Please <strong>do not</strong> send messages like &quot;Hi&quot;, &quot;Hello&quot;, or &quot;Thank you&quot;.</li>
                <li>Simply type the <strong>name of the food</strong> you want to check (for example: &quot;pizza&quot; or &quot;sambar&quot;).</li>
                <li>Do not type individual ingredient names, just send the food name.</li>
              </ul>
            </div>
            <p>
              Once you send the food name, the detective will instantly analyze it against your personal health data and tell you if it is safe to eat.
            </p>
          </div>
        </section>

        {/* Section 4: Need Help */}
        <section className="glass p-6 rounded-2xl border border-white/10">
          <h2 className="text-2xl font-bold mb-4">4. Need More Help?</h2>
          <div className="space-y-3 text-muted-foreground leading-relaxed">
            <p>
              If the mathematical results, percentages, or evidence scores provided by the dashboard seem a bit difficult to understand, don&apos;t worry!
            </p>
            <p>
              We recommend taking a screenshot or copying the text and asking an AI like <strong>ChatGPT</strong>, <strong>Gemini</strong>, or <strong>Claude</strong> to explain it to you in simpler terms. They are great at breaking down complex numbers into easy-to-read summaries.
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
